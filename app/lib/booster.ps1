#Requires -Version 5.0
<#
    Zyon Optimizer - Unlimited Time Booster (background worker)
    -----------------------------------------------------------
    Runs hidden and never expires. Once started it stays on until the user
    stops it (UI button, tray menu or -Stop).

    While ON it does, at OS level:
        * trims the working set of every process (RAM back to the apps)
        * deletes temp files older than one hour (never documents)
        * flushes the DNS cache every 4th cycle
        * puts the foreground app/game on HIGH CPU priority
        * locks the power plan to Ultimate Performance
        * turns off Nagle (low latency) on every network interface
        * stops non-essential telemetry services (DiagTrack, dmwappushservice)

    Everything it changes is recorded and put back on -Stop.

    Usage (the UI does this for you):
        powershell -NoProfile -WindowStyle Hidden -File booster.ps1 -Loop
        powershell -NoProfile -WindowStyle Hidden -File booster.ps1 -Once
        powershell -NoProfile -WindowStyle Hidden -File booster.ps1 -Stop
        powershell -NoProfile -WindowStyle Hidden -File booster.ps1 -Status

    Status file: %TEMP%\zyon-booster.json
#>

[CmdletBinding()]
param(
    [switch]$Loop,
    [switch]$Once,
    [switch]$Stop,
    [switch]$Status,
    [int]$IntervalSeconds = 45
)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$StatusFile = Join-Path $env:TEMP 'zyon-booster.json'
$StopFile = Join-Path $env:TEMP 'zyon-booster.stop'
$script:CimCache = New-Object System.Collections.Hashtable
$script:UltimateGuid = 'e9a42b02-d5df-448d-aa00-03f14749eb61'
$script:TelemetryServices = @('DiagTrack', 'dmwappushservice')

function Now-Ms {
    return [int64](((Get-Date).ToUniversalTime() - [datetime]'1970-01-01T00:00:00Z').TotalMilliseconds)
}

function Get-TotalRam {
    if ($script:CimCache['ram']) { return $script:CimCache['ram'] }
    $value = [double]0
    try { $value = [double](Get-CimInstance -ClassName Win32_ComputerSystem).TotalPhysicalMemory } catch { }
    $script:CimCache['ram'] = $value
    return $value
}

function Get-FreeRam {
    try {
        $os = Get-CimInstance -ClassName Win32_OperatingSystem
        return ([double]$os.FreePhysicalMemory * 1024)
    } catch { return [double]0 }
}

function Read-Status {
    try {
        if (Test-Path -LiteralPath $StatusFile) {
            $raw = [System.IO.File]::ReadAllText($StatusFile)
            if ($raw) { return (ConvertFrom-Json $raw) }
        }
    } catch { }
    return $null
}

function Write-Status {
    param(
        [bool]$On,
        [int]$Pid,
        [int64]$StartedAt,
        [int]$Cycles,
        [int64]$Freed,
        [int64]$LastRun,
        [hashtable]$Extra
    )
    $obj = [ordered]@{
        on        = $On
        pid       = $Pid
        startedAt = $StartedAt
        cycles    = $Cycles
        freed     = $Freed
        lastRun   = $LastRun
        ramFree   = [int64](Get-FreeRam)
        ramTotal  = [int64](Get-TotalRam)
        prio      = 0
        prioName  = ''
        plan      = ''
        nagle     = $false
        svc       = 0
        origPlan  = ''
        nagleGuids = @()
        stopped   = @()
        version   = '3.2'
    }
    if ($Extra) {
        foreach ($key in $Extra.Keys) { $obj[$key] = $Extra[$key] }
    }
    try {
        $json = $obj | ConvertTo-Json -Compress -Depth 4
        $enc = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($StatusFile, $json, $enc)
    } catch { }
}

function Get-RunningPid {
    $s = Read-Status
    if ($s -and $s.on -and $s.pid) {
        if (Get-Process -Id ([int]$s.pid) -ErrorAction SilentlyContinue) {
            return [int]$s.pid
        }
    }
    return 0
}

# ------------------------------------------------------------------ memory
$memType = Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class ZyonMemory {
    [DllImport("psapi.dll", SetLastError = true)]
    public static extern bool EmptyWorkingSet(IntPtr hProcess);
}
'@ -PassThru -ErrorAction SilentlyContinue

$fgType = Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class ZyonForeground {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint pid);
    [DllImport("kernel32.dll", SetLastError = true)] public static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
    [DllImport("kernel32.dll", SetLastError = true)] public static extern bool SetPriorityClass(IntPtr handle, uint cls);
    [DllImport("kernel32.dll", SetLastError = true)] public static extern bool CloseHandle(IntPtr handle);
}
'@ -PassThru -ErrorAction SilentlyContinue

$skip = @('System', 'Idle', 'Registry', 'Memory Compression', 'Secure System')

function Invoke-TrimMemory {
    $freed = [double]0
    $procs = Get-Process -ErrorAction SilentlyContinue
    foreach ($p in $procs) {
        if ($p.Id -eq $PID) { continue }
        if ($skip -contains $p.ProcessName) { continue }
        try {
            $before = $p.WorkingSet64
            if ([ZyonMemory]::EmptyWorkingSet($p.Handle)) {
                try {
                    $after = (Get-Process -Id $p.Id -ErrorAction Stop).WorkingSet64
                    if ($after -lt $before) { $freed += ($before - $after) }
                } catch { }
            }
        } catch { }
    }
    return $freed
}

# ------------------------------------------------------- foreground priority
function Set-ForegroundPriority {
    try {
        if (-not ('ZyonForeground' -as [type])) { return $null }
        $hwnd = [ZyonForeground]::GetForegroundWindow()
        if ($hwnd -eq [IntPtr]::Zero) { return $null }
        $procId = [uint32]0
        [ZyonForeground]::GetWindowThreadProcessId($hwnd, [ref]$procId) | Out-Null
        if ($procId -le 4) { return $null }
        $handle = [ZyonForeground]::OpenProcess(0x0200, $false, $procId)
        if ($handle -eq [IntPtr]::Zero) { return $null }
        $ok = [ZyonForeground]::SetPriorityClass($handle, 0x0080)
        [ZyonForeground]::CloseHandle($handle) | Out-Null
        if (-not $ok) { return $null }
        try { return (Get-Process -Id $procId -ErrorAction Stop).ProcessName } catch { return 'app' }
    } catch { return $null }
}

# ---------------------------------------------------------------- power plan
function Get-ActivePlanGuid {
    try {
        $text = (& powercfg.exe /getactivescheme) -join ' '
        $m = [regex]::Match($text, '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})')
        if ($m.Success) { return $m.Groups[1].Value }
    } catch { }
    return ''
}

function Get-PlanName {
    param([string]$Guid)
    try {
        $list = (& powercfg.exe /list) -join "`n"
        foreach ($line in ($list -split "`n")) {
            if ($line -match [regex]::Escape($Guid)) {
                $m = [regex]::Match($line, '\(([^)]+)\)')
                $names = [regex]::Matches($line, '\(([^)]+)\)')
                if ($names.Count -gt 0) { return $names[$names.Count - 1].Groups[1].Value }
            }
        }
    } catch { }
    return 'Ultimate Performance'
}

function Set-UltimatePlan {
    $orig = Get-ActivePlanGuid
    $list = (& powercfg.exe /list) -join "`n"
    $target = $script:UltimateGuid

    if ($list -notmatch [regex]::Escape($script:UltimateGuid)) {
        $made = (& powercfg.exe -duplicatescheme $script:UltimateGuid) -join ' '
        $m = [regex]::Match($made, '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})')
        if ($m.Success) { $target = $m.Groups[1].Value }
    }

    & powercfg.exe /setactive $target | Out-Null
    return @{ orig = $orig; name = (Get-PlanName -Guid $target) }
}

function Restore-Plan {
    param([string]$Guid)
    if ([string]::IsNullOrEmpty($Guid)) { return }
    & powercfg.exe /setactive $Guid | Out-Null
}

# --------------------------------------------------------------- low latency
$TcpBase = 'HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces'

function Enable-LowLatency {
    $touched = @()
    try {
        foreach ($key in (Get-ChildItem -Path $TcpBase -ErrorAction SilentlyContinue)) {
            try {
                New-ItemProperty -Path $key.PSPath -Name 'TcpAckFrequency' -Value 1 -PropertyType DWord -Force | Out-Null
                New-ItemProperty -Path $key.PSPath -Name 'TCPNoDelay' -Value 1 -PropertyType DWord -Force | Out-Null
                New-ItemProperty -Path $key.PSPath -Name 'TcpDelAckTicks' -Value 0 -PropertyType DWord -Force | Out-Null
                $touched += $key.PSChildName
            } catch { }
        }
    } catch { }
    return $touched
}

function Restore-LowLatency {
    param($Guids)
    if (-not $Guids) { return }
    foreach ($guid in $Guids) {
        $path = Join-Path $TcpBase $guid
        foreach ($name in @('TcpAckFrequency', 'TCPNoDelay', 'TcpDelAckTicks')) {
            try { Remove-ItemProperty -Path $path -Name $name -Force -ErrorAction Stop } catch { }
        }
    }
}

# ------------------------------------------------------------ telemetry svcs
function Stop-TelemetryServices {
    $stopped = @()
    foreach ($name in $script:TelemetryServices) {
        try {
            $svc = Get-Service -Name $name -ErrorAction Stop
            if ($svc.Status -eq 'Running') {
                Stop-Service -Name $name -Force -ErrorAction Stop
                $stopped += $name
            }
        } catch { }
    }
    return $stopped
}

function Restore-TelemetryServices {
    param($Names)
    if (-not $Names) { return }
    foreach ($name in $Names) {
        try { Start-Service -Name $name -ErrorAction Stop } catch { }
    }
}

# -------------------------------------------------------------------- temp
function Clear-OldTemp {
    $freed = [double]0
    $cutoff = (Get-Date).AddHours(-1)
    $targets = @($env:TEMP, (Join-Path $env:SystemRoot 'Temp'))
    foreach ($path in $targets) {
        if ([string]::IsNullOrEmpty($path)) { continue }
        if (-not (Test-Path -LiteralPath $path)) { continue }
        $files = Get-ChildItem -LiteralPath $path -Force -Recurse -File -ErrorAction SilentlyContinue
        foreach ($f in $files) {
            if ($f.LastWriteTime -gt $cutoff) { continue }
            try {
                $size = $f.Length
                Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop
                $freed += $size
            } catch { }
        }
    }
    return $freed
}

function Invoke-Cycle {
    $ramFreed = [double]0
    $tempFreed = [double]0
    try { $ramFreed = Invoke-TrimMemory } catch { }
    try { $tempFreed = Clear-OldTemp } catch { }
    return @{ ram = $ramFreed; temp = $tempFreed; total = ($ramFreed + $tempFreed) }
}

# -------------------------------------------------------------------- modes
if ($Status) {
    $s = Read-Status
    if ($s) { $s | ConvertTo-Json -Compress -Depth 4 } else { '{"on":false}' }
    exit 0
}

if ($Stop) {
    $state = Read-Status

    $running = Get-RunningPid
    if ($running -gt 0) {
        try { Stop-Process -Id $running -Force -ErrorAction Stop } catch { }
    }

    if ($state) {
        Restore-Plan -Guid ([string]$state.origPlan)
        Restore-LowLatency -Guids $state.nagleGuids
        Restore-TelemetryServices -Names $state.stopped
    }

    $cycles = 0
    $freed = [int64]0
    $last = [int64]0
    $started = [int64]0
    if ($state) {
        if ($state.cycles) { $cycles = [int]$state.cycles }
        if ($state.freed) { $freed = [int64]$state.freed }
        if ($state.lastRun) { $last = [int64]$state.lastRun }
        if ($state.startedAt) { $started = [int64]$state.startedAt }
    }
    Write-Status -On $false -Pid 0 -StartedAt $started -Cycles $cycles -Freed $freed -LastRun $last
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    exit 0
}

if ($Once) {
    $result = Invoke-Cycle
    $state = Read-Status
    $cycles = 1
    $freed = [int64]$result.total
    $started = Now-Ms
    $on = $false
    if ($state) {
        if ($state.cycles) { $cycles = [int]$state.cycles + 1 }
        if ($state.freed) { $freed = [int64]$state.freed + [int64]$result.total }
        if ($state.startedAt) { $started = [int64]$state.startedAt }
        $on = [bool]$state.on
    }
    Write-Status -On $on -Pid 0 -StartedAt $started -Cycles $cycles -Freed $freed -LastRun (Now-Ms)
    exit 0
}

if ($Loop) {
    $existing = Get-RunningPid
    if ($existing -gt 0 -and $existing -ne $PID) {
        exit 0
    }
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue

    # --- system level tweaks (reverted on -Stop) ---
    $planInfo = Set-UltimatePlan
    $nagleGuids = Enable-LowLatency
    $stoppedServices = Stop-TelemetryServices

    $started = Now-Ms
    $cycles = 0
    $freed = [int64]0
    $dnsCount = 0
    $prioCount = 0
    $prioName = ''

    $prev = Read-Status
    if ($prev) {
        if ($prev.cycles) { $cycles = [int]$prev.cycles }
        if ($prev.freed) { $freed = [int64]$prev.freed }
        if ($prev.startedAt) { $started = [int64]$prev.startedAt }
    }

    while ($true) {
        if (Test-Path -LiteralPath $StopFile) { break }

        $result = Invoke-Cycle
        $cycles++
        $freed += [int64]$result.total
        $dnsCount++

        $boosted = Set-ForegroundPriority
        if ($boosted) {
            $prioCount++
            $prioName = $boosted
        }

        if ($dnsCount -ge 4) {
            try { & ipconfig.exe /flushdns | Out-Null } catch { }
            $dnsCount = 0
        }

        Write-Status -On $true -Pid $PID -StartedAt $started -Cycles $cycles -Freed $freed -LastRun (Now-Ms) -Extra @{
            prio       = $prioCount
            prioName   = $prioName
            plan       = $planInfo.name
            origPlan   = $planInfo.orig
            nagle      = ($nagleGuids.Count -gt 0)
            nagleGuids = $nagleGuids
            svc        = $stoppedServices.Count
            stopped    = $stoppedServices
        }

        $waited = 0
        while ($waited -lt $IntervalSeconds) {
            if (Test-Path -LiteralPath $StopFile) { break }
            Start-Sleep -Seconds 1
            $waited++
        }
    }

    Restore-Plan -Guid $planInfo.orig
    Restore-LowLatency -Guids $nagleGuids
    Restore-TelemetryServices -Names $stoppedServices

    Write-Status -On $false -Pid 0 -StartedAt $started -Cycles $cycles -Freed $freed -LastRun (Now-Ms)
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    exit 0
}

# no switch: do one quiet cycle, like -Once
$result = Invoke-Cycle
Write-Status -On $false -Pid 0 -StartedAt (Now-Ms) -Cycles 1 -Freed ([int64]$result.total) -LastRun (Now-Ms)
exit 0
