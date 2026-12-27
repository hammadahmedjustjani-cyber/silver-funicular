#Requires -Version 5.0
<#
    ZYOON Free Optimizer - action engine
    ------------------------------------
    Runs one optimisation task and streams progress lines to a text file that
    the UI polls.  Line protocol (pipe separated, UTF-8):

        LOG|<free text>
        STEP|<step-id>|<run|done|skip|err>|<detail free text>
        PCT|<0-100>            (-1 = indeterminate)
        TOTAL|<bytes>
        DONE|ok
        DONE|err|<message>

    Usage:
        powershell -NoProfile -ExecutionPolicy Bypass -File actions.ps1 `
                   -Action clean -Arg "temp,updates" -Progress "C:\...\p.txt"
#>

[CmdletBinding()]
param(
    [string]$Action = '',
    [string]$Arg = '',
    [string]$Progress = ''
)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'
$script:TotalBytes = [double]0
$script:Action = $Action

# --------------------------------------------------------------------------
# progress channel
# --------------------------------------------------------------------------
function Write-Line {
    param([string]$Text)
    if ([string]::IsNullOrEmpty($Progress)) { return }
    try {
        $enc = New-Object System.Text.UTF8Encoding($false)
        $bytes = $enc.GetBytes($Text + "`r`n")
        $fs = [System.IO.File]::Open($Progress, [System.IO.FileMode]::Append,
              [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite)
        $fs.Write($bytes, 0, $bytes.Length)
        $fs.Close()
    } catch { }
}

function Log {
    param([string]$Message)
    if ($null -eq $Message) { return }
    $clean = ($Message -replace '[\r\n]+', ' ').Trim()
    if ($clean.Length -eq 0) { return }
    Write-Line ('LOG|' + $clean)
}

function Step {
    param([string]$Id, [string]$State, [string]$Detail = '')
    Write-Line ('STEP|' + $Id + '|' + $State + '|' + $Detail)
}

function Pct {
    param([int]$Value)
    Write-Line ('PCT|' + $Value)
}

function Format-Size {
    param([double]$Bytes)
    if ($Bytes -ge 1073741824) { return ('{0:N2} GB' -f ($Bytes / 1073741824)) }
    if ($Bytes -ge 1048576) { return ('{0:N1} MB' -f ($Bytes / 1048576)) }
    if ($Bytes -ge 1024) { return ('{0:N0} KB' -f ($Bytes / 1024)) }
    return ('{0:N0} B' -f $Bytes)
}

function Finish {
    param([string]$State = 'ok', [string]$Message = '')
    Write-Line ('TOTAL|' + [int]$script:TotalBytes)
    if ($State -eq 'ok') { Write-Line 'DONE|ok' }
    else { Write-Line ('DONE|err|' + $Message) }
    exit 0
}

function Add-Freed {
    param([double]$Bytes)
    if ($Bytes -gt 0) { $script:TotalBytes += $Bytes }
}

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
function Get-FolderBytes {
    param([string]$Path)
    if ([string]::IsNullOrEmpty($Path)) { return [double]0 }
    if (-not (Test-Path -LiteralPath $Path)) { return [double]0 }
    $sum = [double]0
    try {
        $files = [System.IO.Directory]::EnumerateFiles($Path, '*', [System.IO.SearchOption]::AllDirectories)
        foreach ($file in $files) {
            try { $sum += (New-Object System.IO.FileInfo $file).Length } catch { }
        }
        return $sum
    } catch { }
    try {
        $items = Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue
        foreach ($item in $items) { $sum += $item.Length }
    } catch { }
    return $sum
}

function Remove-Children {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return }
    try {
        $items = Get-ChildItem -LiteralPath $Path -Force -ErrorAction SilentlyContinue
        foreach ($item in $items) {
            try {
                Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue
            } catch { }
        }
    } catch { }
}

function Clear-Folder {
    param([string]$Id, [string]$Path)
    Step $Id 'run' ''
    if ([string]::IsNullOrEmpty($Path) -or -not (Test-Path -LiteralPath $Path)) {
        Step $Id 'skip' ''
        return
    }
    $before = Get-FolderBytes $Path
    Remove-Children $Path
    $after = Get-FolderBytes $Path
    $freed = $before - $after
    if ($freed -lt 0) { $freed = 0 }
    Add-Freed $freed
    Step $Id 'done' (Format-Size $freed)
}

function Clear-Recycle {
    Step 'recycle' 'run' ''
    $freed = [double]0
    $roots = @()
    foreach ($drive in (Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        $roots += (Join-Path ($drive.Name + ':') '$Recycle.Bin')
    }
    foreach ($root in $roots) {
        if (Test-Path -LiteralPath $root) {
            $before = Get-FolderBytes $root
            Remove-Children $root
            $after = Get-FolderBytes $root
            $freed += [Math]::Max(0, $before - $after)
        }
    }
    Add-Freed $freed
    Step 'recycle' 'done' (Format-Size $freed)
}

function Clear-Dumps {
    Step 'dumps' 'run' ''
    $freed = [double]0
    $targets = @(
        (Join-Path $env:LOCALAPPDATA 'CrashDumps'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WER'),
        (Join-Path $env:SystemRoot 'Minidump'),
        (Join-Path $env:SystemRoot 'LiveKernelReports')
    )
    foreach ($t in $targets) {
        if (Test-Path -LiteralPath $t) {
            $before = Get-FolderBytes $t
            Remove-Children $t
            $after = Get-FolderBytes $t
            $freed += [Math]::Max(0, $before - $after)
        }
    }
    Add-Freed $freed
    Step 'dumps' 'done' (Format-Size $freed)
}

function Clear-Thumbnails {
    Step 'thumbs' 'run' ''
    $dir = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer'
    $freed = [double]0
    if (Test-Path -LiteralPath $dir) {
        $items = Get-ChildItem -LiteralPath $dir -Filter 'thumbcache_*.db' -Force -File -ErrorAction SilentlyContinue
        foreach ($item in $items) {
            $size = $item.Length
            $done = $false
            try {
                Remove-Item -LiteralPath $item.FullName -Force -ErrorAction Stop
                $done = $true
            } catch { $done = $false }
            if ($done) { $freed += $size }
        }
    }
    Add-Freed $freed
    Step 'thumbs' 'done' (Format-Size $freed)
}

function Clear-Prefetch {
    Step 'prefetch' 'run' ''
    $dir = Join-Path $env:SystemRoot 'Prefetch'
    $freed = [double]0
    if (Test-Path -LiteralPath $dir) {
        $before = Get-FolderBytes $dir
        $items = Get-ChildItem -LiteralPath $dir -Filter '*.pf' -Force -File -ErrorAction SilentlyContinue
        foreach ($item in $items) { Remove-Item -LiteralPath $item.FullName -Force -ErrorAction SilentlyContinue }
        $after = Get-FolderBytes $dir
        $freed = [Math]::Max(0, $before - $after)
    }
    Add-Freed $freed
    Step 'prefetch' 'done' (Format-Size $freed)
}

function Invoke-DnsFlush {
    Step 'dns' 'run' ''
    try { & ipconfig.exe /flushdns 2>&1 | ForEach-Object { Log $_ } } catch { }
    Step 'dns' 'done' ''
}

function Invoke-RamTrim {
    Step 'ram' 'run' ''
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
    $before = [double]0
    if ($os) { $before = ($os.TotalVisibleMemorySize - $os.FreePhysicalMemory) * 1024 }

    $signature = @'
using System;
using System.Runtime.InteropServices;
public static class ZyoonMem {
    [DllImport("psapi.dll", SetLastError = true)]
    public static extern bool EmptyWorkingSet(IntPtr hProcess);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CloseHandle(IntPtr handle);
    [DllImport("ntdll.dll")]
    public static extern int NtSetSystemInformation(int infoClass, IntPtr info, int length);
    public static int TrimAll() {
        int ok = 0;
        foreach (System.Diagnostics.Process p in System.Diagnostics.Process.GetProcesses()) {
            IntPtr h = IntPtr.Zero;
            try {
                h = OpenProcess(0x0100 | 0x0400, false, p.Id);
                if (h != IntPtr.Zero) {
                    if (EmptyWorkingSet(h)) ok++;
                    CloseHandle(h);
                }
            } catch { }
        }
        return ok;
    }
}
'@
    try {
        Add-Type -TypeDefinition $signature -ErrorAction SilentlyContinue
        $count = [ZyoonMem]::TrimAll()
        Log ("working sets trimmed: " + $count)
    } catch { Log 'working set trim not available' }

    try { [System.GC]::Collect() } catch { }
    try { [System.GC]::WaitForPendingFinalizers() } catch { }

    $os2 = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
    $freed = [double]0
    if ($os2 -and $os) {
        $after = ($os2.TotalVisibleMemorySize - $os2.FreePhysicalMemory) * 1024
        $freed = $before - $after
    }
    if ($freed -lt 0) { $freed = 0 }
    Log ('ram reclaimed approx ' + (Format-Size $freed))
    Step 'ram' 'done' (Format-Size $freed)
}

function Set-PowerPlan {
    param([string]$Plan)
    Step 'power' 'run' ''
    $scheme = 'SCHEME_BALANCED'
    if ($Plan -eq 'high') { $scheme = 'SCHEME_MIN' }
    if ($Plan -eq 'ultimate') { $scheme = 'e9a42b02-d5df-448d-aa00-03f14749eb61' }
    try { & powercfg.exe /setactive $scheme 2>&1 | ForEach-Object { Log $_ } } catch { }
    Step 'power' 'done' $Plan
}

function Set-Hibernate {
    param([string]$Mode)
    Step 'hibernate' 'run' ''
    if ($Mode -eq 'off') { & powercfg.exe /hibernate off 2>&1 | ForEach-Object { Log $_ } }
    else { & powercfg.exe /hibernate on 2>&1 | ForEach-Object { Log $_ } }
    Step 'hibernate' 'done' $Mode
}

function Set-Telemetry {
    param([string]$Mode)
    Step 'telemetry' 'run' ''
    $key = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection'
    if ($Mode -eq 'off') {
        foreach ($svc in @('DiagTrack', 'dmwappushservice')) {
            try {
                Stop-Service -Name $svc -Force -ErrorAction SilentlyContinue
                Set-Service -Name $svc -StartupType Disabled -ErrorAction SilentlyContinue
            } catch { }
        }
        try {
            if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
            New-ItemProperty -Path $key -Name 'AllowTelemetry' -Value 0 -PropertyType DWord -Force | Out-Null
        } catch { }
        Log 'telemetry services disabled'
    } else {
        try {
            Set-Service -Name 'DiagTrack' -StartupType Automatic -ErrorAction SilentlyContinue
            Start-Service -Name 'DiagTrack' -ErrorAction SilentlyContinue
            Set-Service -Name 'dmwappushservice' -StartupType Manual -ErrorAction SilentlyContinue
        } catch { }
        try { Remove-ItemProperty -Path $key -Name 'AllowTelemetry' -Force -ErrorAction SilentlyContinue } catch { }
        Log 'telemetry services restored'
    }
    Step 'telemetry' 'done' $Mode
}

function Set-VisualEffects {
    param([string]$Mode)
    Step 'visualfx' 'run' ''
    $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects'
    try {
        if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
        $value = 0
        if ($Mode -eq 'performance') { $value = 2 }
        New-ItemProperty -Path $key -Name 'VisualFXSetting' -Value $value -PropertyType DWord -Force | Out-Null
        Log ('visual effects set to ' + $Mode)
    } catch { }
    Step 'visualfx' 'done' $Mode
}

function Invoke-Sfc {
    Step 'sfc' 'run' ''
    Pct (-1)
    try {
        & cmd.exe /c "sfc /scannow" 2>&1 | ForEach-Object {
            $text = [string]$_
            $text = $text -replace "`0", ''
            if ($text.Trim().Length -gt 0) { Log $text.Trim() }
        }
    } catch { }
    Step 'sfc' 'done' ''
}

function Invoke-Dism {
    Step 'dism' 'run' ''
    try {
        $dism = Join-Path $env:SystemRoot 'System32\Dism.exe'
        & $dism /Online /Cleanup-Image /RestoreHealth 2>&1 | ForEach-Object {
            $text = [string]$_
            if ($text -match '(\d+[\.,]\d+)%') {
                $p = [double]($matches[1] -replace ',', '.')
                Pct ([int]$p)
            }
            if ($text.Trim().Length -gt 0) { Log $text.Trim() }
        }
    } catch { }
    Step 'dism' 'done' ''
}

function Invoke-DiskOptimize {
    Step 'disktrim' 'run' ''
    $letter = $env:SystemDrive.TrimEnd(':')
    try {
        Optimize-Volume -DriveLetter $letter -Verbose 4>&1 | ForEach-Object {
            $text = [string]$_
            if ($text.Trim().Length -gt 0) { Log $text.Trim() }
            if ($text -match '(\d+)\s*%') { Pct ([int]$matches[1]) }
        }
    } catch { Log 'volume optimisation reported an error' }
    Step 'disktrim' 'done' ''
}


function New-RestorePoint {
    Step 'restorepoint' 'run' ''
    Pct (-1)
    try {
        Enable-ComputerRestore -Drive "$env:SystemDrive\" -ErrorAction SilentlyContinue
        Checkpoint-Computer -Description 'ZYOON Free Optimizer' -RestorePointType 'MODIFY_SETTINGS' -ErrorAction Stop
        Log 'restore point created'
    } catch {
        Log 'restore point skipped (System Protection is off or limit reached)'
    }
    Step 'restorepoint' 'done' ''
}

function Set-AdvertisingId {
    param([string]$Mode)
    Step 'adid' 'run' ''
    $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo'
    try {
        if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
        $value = 1
        if ($Mode -eq 'off') { $value = 0 }
        New-ItemProperty -Path $key -Name 'Enabled' -Value $value -PropertyType DWord -Force | Out-Null
        Log ('advertising id set to ' + $Mode)
    } catch { }
    Step 'adid' 'done' $Mode
}

function Invoke-PingTest {
    Step 'ping' 'run' ''
    try {
        $results = Test-Connection -ComputerName '1.1.1.1' -Count 4 -ErrorAction SilentlyContinue
        if ($results) {
            $sum = 0
            $count = 0
            foreach ($r in $results) {
                if ($null -ne $r.ResponseTime) { $sum += $r.ResponseTime; $count++ }
            }
            if ($count -gt 0) {
                $avg = [int]($sum / $count)
                Log ('ping average ' + $avg + ' ms')
                Step 'ping' 'done' ($avg.ToString() + ' ms')
            } else {
                Step 'ping' 'done' ''
            }
        } else {
            Log 'no reply from 1.1.1.1'
            Step 'ping' 'done' ''
        }
    } catch { Step 'ping' 'skip' '' }
}

function Invoke-Benchmark {
    Step 'bench-cpu' 'run' ''
    Log 'measuring processor...'
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $ops = 0
    $acc = [double]0
    while ($sw.ElapsedMilliseconds -lt 1100) {
        $j = 0
        while ($j -lt 20000) {
            $acc += [Math]::Sqrt($j)
            $j++
            $ops++
        }
    }
    $sw.Stop()
    $ms = [double]$sw.ElapsedMilliseconds
    if ($ms -lt 1) { $ms = 1 }
    $cpuScore = [int]($ops / $ms)
    if ($cpuScore -lt 1) { $cpuScore = 1 }
    Write-Line ('BENCH|cpu|' + $cpuScore)
    Step 'bench-cpu' 'done' ($cpuScore.ToString() + ' ops/ms')
    Log ('processor: ' + $cpuScore + ' ops/ms')
    Pct 30

    Step 'bench-mem' 'run' ''
    Log 'measuring memory...'
    $size = 33554432
    $src = New-Object byte[] $size
    $dst = New-Object byte[] $size
    $rounds = 10
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    for ($k = 0; $k -lt $rounds; $k++) { [System.Array]::Copy($src, $dst, $size) }
    $sw.Stop()
    $mb = [double]($size * $rounds) / 1048576
    $sec = [double]$sw.ElapsedMilliseconds / 1000
    if ($sec -le 0.0005) { $sec = 0.0005 }
    $memMbps = [int]($mb / $sec)
    if ($memMbps -lt 1) { $memMbps = 1 }
    Write-Line ('BENCH|memory|' + $memMbps)
    Step 'bench-mem' 'done' ($memMbps.ToString() + ' MB/s')
    Log ('memory: ' + $memMbps + ' MB/s')
    Pct 55

    Step 'bench-disk' 'run' ''
    Log 'measuring the system drive...'
    $path = Join-Path $env:TEMP 'zyon-bench.tmp'
    $chunk = New-Object byte[] 4194304
    $rnd = New-Object System.Random 7
    $rnd.NextBytes($chunk)
    $writeMbps = 0
    $readMbps = 0
    $totalMb = [double](4 * 16)
    try {
        $fs = [System.IO.File]::Create($path)
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        for ($k = 0; $k -lt 16; $k++) { $fs.Write($chunk, 0, $chunk.Length) }
        $fs.Flush()
        $fs.Close()
        $sw.Stop()
        $sec = [double]$sw.ElapsedMilliseconds / 1000
        if ($sec -le 0.001) { $sec = 0.001 }
        $writeMbps = [int]($totalMb / $sec)
        if ($writeMbps -lt 1) { $writeMbps = 1 }

        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $in = [System.IO.File]::OpenRead($path)
        $buf = New-Object byte[] 4194304
        while ($in.Read($buf, 0, $buf.Length) -gt 0) { }
        $in.Close()
        $sw.Stop()
        $sec = [double]$sw.ElapsedMilliseconds / 1000
        if ($sec -le 0.001) { $sec = 0.001 }
        $readMbps = [int]($totalMb / $sec)
        if ($readMbps -lt 1) { $readMbps = 1 }
    } catch {
        $writeMbps = 0
        $readMbps = 0
    }
    Remove-Item $path -Force -ErrorAction SilentlyContinue
    Write-Line ('BENCH|writing|' + $writeMbps)
    Write-Line ('BENCH|reading|' + $readMbps)
    Step 'bench-disk' 'done' ('' + $writeMbps + ' / ' + $readMbps + ' MB/s')
    Log ('disk write ' + $writeMbps + ' MB/s, read ' + $readMbps + ' MB/s')
    Pct 85

    $procCount = 0
    try { $procCount = @(Get-Process).Count } catch { $procCount = 0 }
    Write-Line ('BENCH|processes|' + $procCount)

    $score = [double]300
    $score += [Math]::Min(9000, $cpuScore) * 0.05
    $score += [Math]::Min(20000, $memMbps) * 0.012
    $score += [Math]::Min(3000, $writeMbps) * 0.10
    $score += [Math]::Min(6000, $readMbps) * 0.06
    $score += [Math]::Min(300, $procCount) * 0.15
    $final = [int][Math]::Round($score)
    if ($final -lt 1) { $final = 1 }
    Write-Line ('BENCH|score|' + $final)
    Log ('score: ' + $final)
    Pct 100
    Step 'bench' 'done' ''
}

# --------------------------------------------------------------------------
# cleaner helpers used by the Cleanup screen
# --------------------------------------------------------------------------
function Remove-Glob {
    param([string[]]$Patterns)
    $freed = [double]0
    foreach ($pattern in $Patterns) {
        if ([string]::IsNullOrEmpty($pattern)) { continue }
        try {
            $items = Get-ChildItem -Path $pattern -Force -ErrorAction SilentlyContinue
            foreach ($item in $items) {
                if ($item.PSIsContainer) {
                    $before = Get-FolderBytes $item.FullName
                    Remove-Children $item.FullName
                    Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction SilentlyContinue
                    $after = Get-FolderBytes $item.FullName
                    $freed += [Math]::Max(0, ($before - $after))
                } else {
                    $size = $item.Length
                    $done = $false
                    try {
                        Remove-Item -LiteralPath $item.FullName -Force -ErrorAction Stop
                        $done = $true
                    } catch { $done = $false }
                    if ($done) { $freed += $size }
                }
            }
        } catch { }
    }
    return $freed
}

function Clear-Cache {
    Step 'cache' 'run' ''
    $patterns = @(
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\INetCache\*'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer\thumbcache_*.db'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Caches\*'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WebCache\*.log')
    )
    $freed = Remove-Glob $patterns
    Add-Freed $freed
    Step 'cache' 'done' (Format-Size $freed)
}

function Clear-TempAll {
    Step 'temp' 'run' ''
    $freed = [double]0
    $targets = @($env:TEMP, (Join-Path $env:SystemRoot 'Temp'))
    foreach ($path in $targets) {
        if ([string]::IsNullOrEmpty($path)) { continue }
        if (-not (Test-Path -LiteralPath $path)) { continue }
        $before = Get-FolderBytes $path
        Remove-Children $path
        $after = Get-FolderBytes $path
        $freed += [Math]::Max(0, ($before - $after))
    }
    Add-Freed $freed
    Step 'temp' 'done' (Format-Size $freed)
}

function Clear-Logs {
    Step 'logs' 'run' ''
    $patterns = @(
        (Join-Path $env:SystemRoot 'Logs\*'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WER\*'),
        (Join-Path $env:LOCALAPPDATA 'Temp\*.log'),
        (Join-Path $env:SystemRoot 'Panther\*.log')
    )
    $freed = Remove-Glob $patterns
    Add-Freed $freed
    Step 'logs' 'done' (Format-Size $freed)
}

function Clear-BrowserCache {
    Step 'browser' 'run' ''
    $local = $env:LOCALAPPDATA
    $roam = $env:APPDATA
    $patterns = @(
        (Join-Path $local 'Google\Chrome\User Data\*\Cache\*'),
        (Join-Path $local 'Google\Chrome\User Data\*\Code Cache\*'),
        (Join-Path $local 'Google\Chrome\User Data\*\GPUCache\*'),
        (Join-Path $local 'Microsoft\Edge\User Data\*\Cache\*'),
        (Join-Path $local 'Microsoft\Edge\User Data\*\Code Cache\*'),
        (Join-Path $local 'Microsoft\Edge\User Data\*\GPUCache\*'),
        (Join-Path $local 'Opera Software\Opera GX Stable\Cache\*'),
        (Join-Path $local 'Opera Software\Opera GX Stable\Code Cache\*'),
        (Join-Path $roam 'Opera Software\Opera GX Stable\Cache\*'),
        (Join-Path $local 'Mozilla\Firefox\Profiles\*\cache2\*'),
        (Join-Path $local 'BraveSoftware\Brave-Browser\User Data\*\Cache\*')
    )
    $freed = Remove-Glob $patterns
    Add-Freed $freed
    Step 'browser' 'done' (Format-Size $freed)
}

function Clear-Discord {
    Step 'discord' 'run' ''
    $roam = $env:APPDATA
    $patterns = @(
        (Join-Path $roam 'discord\Cache\*'),
        (Join-Path $roam 'discord\Code Cache\*'),
        (Join-Path $roam 'discord\GPUCache\*'),
        (Join-Path $roam 'discordcanary\Cache\*')
    )
    $freed = Remove-Glob $patterns
    Add-Freed $freed
    Step 'discord' 'done' (Format-Size $freed)
}

function Clear-SteamLogs {
    Step 'steamlogs' 'run' ''
    $patterns = @()
    if ($env:ProgramFiles) { $patterns += (Join-Path $env:ProgramFiles 'Steam\logs\*') }
    if (${env:ProgramFiles(x86)}) { $patterns += (Join-Path ${env:ProgramFiles(x86)} 'Steam\logs\*') }
    if ($env:LOCALAPPDATA) {
        $patterns += (Join-Path $env:LOCALAPPDATA 'EpicGamesLauncher\Saved\Logs\*')
        $patterns += (Join-Path $env:LOCALAPPDATA 'EpicGamesLauncher\Saved\webcache\*')
    }
    $freed = Remove-Glob $patterns
    Add-Freed $freed
    Step 'steamlogs' 'done' (Format-Size $freed)
}

function Clear-CrashReports {
    Clear-Dumps
}

function Clear-OldWindows {
    Step 'oldwindows' 'run' ''
    $target = Join-Path $env:SystemDrive 'Windows.old'
    $freed = [double]0
    if (Test-Path -LiteralPath $target) {
        $before = Get-FolderBytes $target
        try {
            & cmd.exe /c "takeown /f `"$target`" /r /d y >nul 2>&1 & icacls `"$target`" /grant *S-1-5-32-544:F /t /c /q >nul 2>&1 & rd /s /q `"$target`" >nul 2>&1"
        } catch { }
        Start-Sleep -Milliseconds 900
        $after = Get-FolderBytes $target
        $freed = [Math]::Max(0, ($before - $after))
    }
    Add-Freed $freed
    Step 'oldwindows' 'done' (Format-Size $freed)
}

function Invoke-DeepClean {
    Step 'deepclean' 'run' ''
    Pct 10
    Log 'removing old Windows component versions - this can take a few minutes'
    $dism = Join-Path $env:SystemRoot 'System32\Dism.exe'
    if (-not (Test-Path $dism)) { $dism = 'Dism.exe' }
    try {
        $out = & $dism /Online /Cleanup-Image /StartComponentCleanup /ResetBase 2>&1
        $i = 0
        foreach ($line in $out) {
            $i++
            if ($i % 12 -eq 0) { Pct ([int](10 + ($i % 70))) }
            Log ([string]$line)
        }
    } catch { Log 'dism could not run' }
    Pct 95
    Step 'deepclean' 'done' ''
    Pct 100
}

function Get-BoosterFreed {
    $path = Join-Path $env:TEMP 'zyon-booster.json'
    if (-not (Test-Path -LiteralPath $path)) { return [double]0 }
    try {
        $raw = [System.IO.File]::ReadAllText($path)
        if (-not $raw) { return [double]0 }
        $obj = ConvertFrom-Json $raw
        if ($obj -and $null -ne $obj.freed) { return [double]$obj.freed }
    } catch { }
    return [double]0
}

function Invoke-BoostNow {
    Step 'boost' 'run' ''
    Pct 12
    $before = Get-BoosterFreed
    $script = Join-Path $PSScriptRoot 'booster.ps1'
    if (Test-Path $script) {
        try {
            & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "$script" -Once | Out-Null
        } catch { Log 'booster worker did not answer' }
    }
    Pct 85
    $after = Get-BoosterFreed
    $delta = $after - $before
    if ($delta -lt 0) { $delta = 0 }
    Add-Freed $delta
    Log ('booster freed ' + (Format-Size $delta))
    Step 'boost' 'done' (Format-Size $delta)
    Pct 100
}

# --------------------------------------------------------------------------
# task definitions
# --------------------------------------------------------------------------
function Invoke-CleanSet {
    param([string]$Ids)
    $list = @()
    if ([string]::IsNullOrEmpty($Ids)) { $Ids = 'cache,temp,logs,browser,discord,steamlogs,crash' }
    foreach ($part in $Ids.Split(',')) {
        $v = $part.Trim()
        if ($v.Length -gt 0) { $list += $v }
    }
    $count = $list.Count
    $index = 0
    foreach ($id in $list) {
        $index++
        if ($count -gt 0) { Pct ([int](($index - 1) * 100 / $count)) }
        switch ($id) {
            'cache'      { Clear-Cache }
            'temp'       { Clear-TempAll }
            'temp-win'   { Clear-Folder 'temp-win' (Join-Path $env:SystemRoot 'Temp') }
            'logs'       { Clear-Logs }
            'recycle'    { Clear-Recycle }
            'browser'    { Clear-BrowserCache }
            'discord'    { Clear-Discord }
            'steamlogs'  { Clear-SteamLogs }
            'crash'      { Clear-CrashReports }
            'oldwindows' { Clear-OldWindows }
            'deepclean'  { Invoke-DeepClean }
            'updates'    { Clear-Folder 'updates' (Join-Path $env:SystemRoot 'SoftwareDistribution\Download') }
            'delivery'   { Clear-Folder 'delivery' (Join-Path $env:SystemRoot 'ServiceProfiles\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization') }
            'inetcache'  { Clear-Folder 'inetcache' (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\INetCache') }
            'thumbs'     { Clear-Thumbnails }
            'dumps'      { Clear-Dumps }
            'prefetch'   { Clear-Prefetch }
            default      { Step $id 'skip' '' }
        }
    }
    Pct 100
}

# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
$act = ''
if ($Action) { $act = $Action.ToLower() }
$argval = ''
if ($Arg) { $argval = $Arg.ToLower() }

Write-Line ('LOG|action: ' + $act)
Pct 0

switch ($act) {
    'quickboost' {
        Clear-Cache
        Pct 12
        Clear-TempAll
        Pct 30
        Clear-Logs
        Pct 42
        Clear-BrowserCache
        Pct 54
        Clear-Discord
        Pct 62
        Clear-SteamLogs
        Pct 68
        Clear-Dumps
        Pct 76
        Clear-Recycle
        Pct 84
        Invoke-DnsFlush
        Pct 92
        Invoke-RamTrim
        Pct 98
        Invoke-BoostNow
        Pct 100
    }
    'clean' {
        Invoke-CleanSet $argval
    }
    'ramtrim' {
        Invoke-RamTrim
    }
    'dnsflush' {
        Invoke-DnsFlush
    }
    'recycle' {
        Clear-Recycle
    }
    'powerplan' {
        Set-PowerPlan $argval
    }
    'hibernate' {
        Set-Hibernate $argval
    }
    'telemetry' {
        Set-Telemetry $argval
    }
    'visualfx' {
        Set-VisualEffects $argval
    }
    'repair' {
        if ($argval -eq 'dism') { Invoke-Dism }
        elseif ($argval -eq 'sfc') { Invoke-Sfc }
        else { Invoke-Sfc; Invoke-Dism }
    }
    'diskopt' {
        Invoke-DiskOptimize
    }
    'restorepoint' {
        New-RestorePoint
    }
    'adid' {
        Set-AdvertisingId $argval
    }
    'ping' {
        Invoke-PingTest
    }
    'boost' {
        Invoke-BoostNow
    }
    'deepclean' {
        Invoke-DeepClean
    }
    'benchmark' {
        Invoke-Benchmark
    }
    'uninstall' {
        Step 'uninstall' 'run' ''
        $target = Split-Path -Parent $PSScriptRoot
        if ($target -and ($target -match 'Zy[a-zA-Z]*nOptimizer$')) {
            $cmd = 'timeout /t 3 >nul & rmdir /s /q "' + $target + '"'
            Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $cmd -WindowStyle Hidden
        }
        Step 'uninstall' 'done' ''
    }
    default {
        Log ('unknown action: ' + $act)
        Finish 'err' 'unknown action'
    }
}

Finish 'ok'
