#Requires -Version 5.0
<#
    Zyon Optimizer - Unlimited Time Booster (background worker)
    -----------------------------------------------------------
    Runs hidden. Every cycle it:
        * trims the working set of every process (RAM back to apps),
        * deletes temp files older than one hour,
        * flushes the DNS cache every few cycles.
    It keeps going until it is stopped - no time limit, no expiry.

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
        [int64]$LastRun
    )
    $obj = [pscustomobject]@{
        on        = $On
        pid       = $Pid
        startedAt = $StartedAt
        cycles    = $Cycles
        freed     = $Freed
        lastRun   = $LastRun
        ramFree   = [int64](Get-FreeRam)
        ramTotal  = [int64](Get-TotalRam)
        version   = '3.1'
    }
    try {
        $json = $obj | ConvertTo-Json -Compress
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
    if ($s) { $s | ConvertTo-Json -Compress } else { '{"on":false}' }
    exit 0
}

if ($Stop) {
    $running = Get-RunningPid
    if ($running -gt 0) {
        try { Stop-Process -Id $running -Force -ErrorAction Stop } catch { }
    }
    $s = Read-Status
    $cycles = 0
    $freed = [int64]0
    $last = [int64]0
    $started = [int64]0
    if ($s) {
        if ($s.cycles) { $cycles = [int]$s.cycles }
        if ($s.freed) { $freed = [int64]$s.freed }
        if ($s.lastRun) { $last = [int64]$s.lastRun }
        if ($s.startedAt) { $started = [int64]$s.startedAt }
    }
    Write-Status -On $false -Pid 0 -StartedAt $started -Cycles $cycles -Freed $freed -LastRun $last
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    exit 0
}

if ($Once) {
    $result = Invoke-Cycle
    $s = Read-Status
    $cycles = 1
    $freed = [int64]$result.total
    $started = Now-Ms
    $on = $false
    if ($s) {
        if ($s.cycles) { $cycles = [int]$s.cycles + 1 }
        if ($s.freed) { $freed = [int64]$s.freed + [int64]$result.total }
        if ($s.startedAt) { $started = [int64]$s.startedAt }
        $on = [bool]$s.on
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

    $started = Now-Ms
    $cycles = 0
    $freed = [int64]0
    $dnsCount = 0

    $prev = Read-Status
    if ($prev) {
        if ($prev.cycles) { $cycles = [int]$prev.cycles }
        if ($prev.freed) { $freed = [int64]$prev.freed }
    }

    while ($true) {
        if (Test-Path -LiteralPath $StopFile) { break }

        $result = Invoke-Cycle
        $cycles++
        $freed += [int64]$result.total
        $dnsCount++

        if ($dnsCount -ge 4) {
            try { & ipconfig.exe /flushdns | Out-Null } catch { }
            $dnsCount = 0
        }

        Write-Status -On $true -Pid $PID -StartedAt $started -Cycles $cycles -Freed $freed -LastRun (Now-Ms)

        $waited = 0
        while ($waited -lt $IntervalSeconds) {
            if (Test-Path -LiteralPath $StopFile) { break }
            Start-Sleep -Seconds 1
            $waited++
        }
    }

    Write-Status -On $false -Pid 0 -StartedAt $started -Cycles $cycles -Freed $freed -LastRun (Now-Ms)
    Remove-Item -LiteralPath $StopFile -Force -ErrorAction SilentlyContinue
    exit 0
}

# no switch: do one quiet cycle, like -Once
$result = Invoke-Cycle
Write-Status -On $false -Pid 0 -StartedAt (Now-Ms) -Cycles 1 -Freed ([int64]$result.total) -LastRun (Now-Ms)
exit 0
