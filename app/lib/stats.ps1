#Requires -Version 5.0
<#
    ZYOON Free Optimizer - full system report.
    Writes one JSON document to -Out (UTF-8, no BOM).

        powershell -NoProfile -ExecutionPolicy Bypass -File stats.ps1 -Out "C:\...\stats.json"
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out
)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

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
        foreach ($item in (Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue)) {
            $sum += $item.Length
        }
    } catch { }
    return $sum
}

function Sum-GlobBytes {
    param([string[]]$Patterns)
    $sum = [double]0
    foreach ($pattern in $Patterns) {
        if ([string]::IsNullOrEmpty($pattern)) { continue }
        try {
            foreach ($item in (Get-Item -Path $pattern -Force -ErrorAction SilentlyContinue)) {
                if ($item.PSIsContainer) { $sum += Get-FolderBytes $item.FullName }
                else { $sum += $item.Length }
            }
        } catch { }
    }
    return $sum
}

function Get-FileSetBytes {
    param([string]$Path, [string]$Filter)
    if ([string]::IsNullOrEmpty($Path) -or -not (Test-Path -LiteralPath $Path)) { return [double]0 }
    $sum = [double]0
    try {
        foreach ($item in (Get-ChildItem -LiteralPath $Path -Filter $Filter -Force -File -ErrorAction SilentlyContinue)) {
            $sum += $item.Length
        }
    } catch { }
    return $sum
}

function Test-Admin {
    try {
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($id)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch { return $false }
}

# ---------------------------------------------------------------- OS / CPU
$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1

$osName = 'Windows'
if ($os) {
    $osName = $os.Caption
}
$build = ''
if ($os) {
    $build = [string]$os.BuildNumber + ' / ' + [string]$os.Version
}

$cpuName = 'CPU'
$cpuLoad = 0
$cores = 0
if ($cpu) {
    $cpuName = ([string]$cpu.Name).Trim()
    $cpuLoad = [int]$cpu.LoadPercentage
    $cores = [int]$cpu.NumberOfCores
}

$ramTotal = [double]0
$ramFree = [double]0
$ramPct = 0
$uptimeHours = 0
if ($os) {
    $ramTotal = [double]$os.TotalVisibleMemorySize * 1024
    $ramFree = [double]$os.FreePhysicalMemory * 1024
    if ($ramTotal -gt 0) {
        $ramPct = [int]([Math]::Round((($ramTotal - $ramFree) / $ramTotal) * 100))
    }
    try {
        $boot = $os.LastBootUpTime
        $uptimeHours = [Math]::Round(((Get-Date) - $boot).TotalHours, 1)
    } catch { }
}

# ---------------------------------------------------------------- disks
$disks = @()
foreach ($disk in (Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3')) {
    $total = [double]$disk.Size
    $free = [double]$disk.FreeSpace
    if ($total -le 0) { continue }
    $disks += [pscustomobject]@{
        letter  = [string]$disk.DeviceID
        total   = [double][Math]::Round($total)
        free    = [double][Math]::Round($free)
        usedPct = [int]([Math]::Round((($total - $free) / $total) * 100))
    }
}

# ---------------------------------------------------------------- junk sizes
$winDir = $env:SystemRoot
$localApp = $env:LOCALAPPDATA
$roamApp = $env:APPDATA
$programFilesX86 = ${env:ProgramFiles(x86)}

$browserPatterns = @(
    (Join-Path $localApp 'Google\Chrome\User Data\*\Cache'),
    (Join-Path $localApp 'Google\Chrome\User Data\*\Code Cache'),
    (Join-Path $localApp 'Google\Chrome\User Data\*\GPUCache'),
    (Join-Path $localApp 'Microsoft\Edge\User Data\*\Cache'),
    (Join-Path $localApp 'Microsoft\Edge\User Data\*\Code Cache'),
    (Join-Path $localApp 'Microsoft\Edge\User Data\*\GPUCache'),
    (Join-Path $localApp 'Opera Software\Opera GX Stable\Cache'),
    (Join-Path $localApp 'Opera Software\Opera GX Stable\Code Cache'),
    (Join-Path $roamApp 'Opera Software\Opera GX Stable\Cache'),
    (Join-Path $localApp 'Mozilla\Firefox\Profiles\*\cache2'),
    (Join-Path $localApp 'BraveSoftware\Brave-Browser\User Data\*\Cache')
)

$discordPatterns = @(
    (Join-Path $roamApp 'discord\Cache'),
    (Join-Path $roamApp 'discord\Code Cache'),
    (Join-Path $roamApp 'discord\GPUCache')
)

$steamPatterns = @(
    (Join-Path $localApp 'EpicGamesLauncher\Saved\Logs'),
    (Join-Path $localApp 'EpicGamesLauncher\Saved\webcache')
)
if ($env:ProgramFiles) { $steamPatterns += (Join-Path $env:ProgramFiles 'Steam\logs') }
if ($programFilesX86) { $steamPatterns += (Join-Path $programFilesX86 'Steam\logs') }

$junk = [pscustomobject]@{
    cache      = (Get-FolderBytes (Join-Path $localApp 'Microsoft\Windows\INetCache')) +
                 (Get-FileSetBytes (Join-Path $localApp 'Microsoft\Windows\Explorer') 'thumbcache_*.db') +
                 (Get-FolderBytes (Join-Path $localApp 'Microsoft\Windows\Caches'))
    temp       = (Get-FolderBytes $env:TEMP) + (Get-FolderBytes (Join-Path $winDir 'Temp'))
    logs       = (Get-FolderBytes (Join-Path $winDir 'Logs')) +
                 (Get-FolderBytes (Join-Path $localApp 'Microsoft\Windows\WER'))
    recycle    = Get-FolderBytes ($env:SystemDrive + '\$Recycle.Bin')
    browser    = Sum-GlobBytes $browserPatterns
    discord    = Sum-GlobBytes $discordPatterns
    steamlogs  = Sum-GlobBytes $steamPatterns
    crash      = (Get-FolderBytes (Join-Path $localApp 'CrashDumps')) +
                 (Get-FolderBytes (Join-Path $winDir 'Minidump')) +
                 (Get-FolderBytes (Join-Path $winDir 'LiveKernelReports'))
    oldwindows = Get-FolderBytes (Join-Path $env:SystemDrive 'Windows.old')
}

# ---------------------------------------------------------------- state
$startupCount = 0
$startupItems = @()
try {
    $startupCount = @(Get-CimInstance Win32_StartupCommand).Count
} catch { }
try {
    $runKeys = @(
        'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run'
    )
    foreach ($key in $runKeys) {
        if (-not (Test-Path $key)) { continue }
        $props = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        if (-not $props) { continue }
        foreach ($prop in $props.PSObject.Properties) {
            if ($prop.Name -like 'PS*') { continue }
            $cmd = [string]$prop.Value
            if ($cmd.Length -eq 0) { continue }
            $startupItems += [pscustomobject]@{
                name     = [string]$prop.Name
                command  = $cmd
                location = $key
            }
        }
    }
} catch { }
if ($startupCount -lt $startupItems.Count) { $startupCount = $startupItems.Count }

$powerPlan = ''
try {
    $raw = (& powercfg.exe /getactivescheme) -join ' '
    if ($raw -match '\((.*?)\)\s*$') {
        $powerPlan = $matches[1]
    } elseif ($raw -match ':\s*(.+)$') {
        $powerPlan = $matches[1].Trim()
    }
} catch { }

$hibernate = $false
try {
    $hb = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Power' -Name 'HibernateEnabled'
    if ($hb.HibernateEnabled -eq 1) { $hibernate = $true }
} catch { }

$telemetryOff = $false
try {
    $tel = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection' -Name 'AllowTelemetry'
    if ($tel.AllowTelemetry -eq 0) { $telemetryOff = $true }
} catch { }

$adIdOff = $false
try {
    $ad = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\AdvertisingInfo' -Name 'Enabled'
    if ($ad.Enabled -eq 0) { $adIdOff = $true }
} catch { }

$visualFx = 0
try {
    $vf = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -Name 'VisualFXSetting'
    $visualFx = [int]$vf.VisualFXSetting
} catch { }


# ---------------------------------------------------------------- hardware extras
$gpu = ''
try {
    $gpu = ([string]($vga = Get-CimInstance Win32_VideoController |
        Where-Object { $_.Name -notmatch 'Basic Display|Remote Display' } |
        Select-Object -First 1).Name).Trim()
} catch { }

$ramSpeed = 0
$ramModules = 0
try {
    $sticks = @(Get-CimInstance Win32_PhysicalMemory)
    $ramModules = $sticks.Count
    if ($ramModules -gt 0) {
        $ramSpeed = [int]($sticks | Measure-Object -Property Speed -Maximum).Maximum
    }
} catch { }

$mediaType = 'Disk'
try {
    $physical = Get-PhysicalDisk -ErrorAction SilentlyContinue |
        Where-Object { $_.MediaType -ne 'Unspecified' } |
        Select-Object -First 1
    if ($physical) {
        $mediaType = [string]$physical.MediaType
        if ($mediaType -eq 'HDD') { $mediaType = 'HDD' }
    }
} catch { }

$winVer = ''
try {
    $cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $winVer = [string]$cv.DisplayVersion
} catch { }

$procCount = 0
$svcRunning = 0
try { $procCount = @(Get-Process).Count } catch { }
try { $svcRunning = @(Get-Service | Where-Object { $_.Status -eq 'Running' }).Count } catch { }

$netName = ''
$netIpv4 = ''
$netGateway = ''
$netDns = ''
$netLink = ''
try {
    $cfg = Get-NetIPConfiguration -ErrorAction SilentlyContinue |
        Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1
    if ($cfg) {
        $netName = [string]$cfg.InterfaceAlias
        $netIpv4 = [string]$cfg.IPv4Address.IPAddress
        $netGateway = [string]$cfg.IPv4DefaultGateway.NextHop
        $dnsList = @()
        foreach ($srv in @($cfg.DNSServer)) {
            foreach ($addr in @($srv.ServerAddresses)) { $dnsList += [string]$addr }
        }
        $netDns = ($dnsList -join ', ')
    }
    $adapter = Get-NetAdapter -ErrorAction SilentlyContinue |
        Where-Object { $_.Status -eq 'Up' } | Select-Object -First 1
    if ($adapter) { $netLink = [string]$adapter.LinkSpeed }
} catch { }

$report = [pscustomobject]@{
    time         = (Get-Date).ToString('s')
    os           = $osName
    build        = $build
    cpu          = $cpuName
    cores        = $cores
    cpuLoad      = $cpuLoad
    ramTotal     = $ramTotal
    ramFree      = $ramFree
    ramUsedPct   = $ramPct
    uptimeHours  = $uptimeHours
    admin        = (Test-Admin)
    hostname     = $env:COMPUTERNAME
    user         = $env:USERNAME
    sysDrive     = $env:SystemDrive
    powerPlan    = $powerPlan
    hibernate    = $hibernate
    telemetryOff = $telemetryOff
    visualFx     = $visualFx
    adIdOff      = $adIdOff
    startupCount = $startupCount
    startup      = @($startupItems)
    gpu          = $gpu
    ramSpeed     = $ramSpeed
    ramModules   = $ramModules
    mediaType    = $mediaType
    winVer       = $winVer
    processes    = $procCount
    services     = $svcRunning
    net          = [pscustomobject]@{
        name    = $netName
        ipv4    = $netIpv4
        gateway = $netGateway
        dns     = $netDns
        link    = $netLink
    }
    disks        = $disks
    junk         = $junk
}

$json = $report | ConvertTo-Json -Depth 5 -Compress
$enc = New-Object System.Text.UTF8Encoding($false)
try {
    [System.IO.File]::WriteAllText($Out, $json, $enc)
} catch { }
