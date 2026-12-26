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
        foreach ($item in (Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue)) {
            $sum += $item.Length
        }
    } catch { }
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
$junk = [pscustomobject]@{
    temp      = Get-FolderBytes $env:TEMP
    tempwin   = Get-FolderBytes (Join-Path $winDir 'Temp')
    updates   = Get-FolderBytes (Join-Path $winDir 'SoftwareDistribution\Download')
    delivery  = Get-FolderBytes (Join-Path $winDir 'ServiceProfiles\NetworkService\AppData\Local\Microsoft\Windows\DeliveryOptimization')
    thumbs    = Get-FileSetBytes (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\Explorer') 'thumbcache_*.db'
    recycle   = Get-FolderBytes ($env:SystemDrive + '\$Recycle.Bin')
    dumps     = (Get-FolderBytes (Join-Path $env:LOCALAPPDATA 'CrashDumps')) +
                (Get-FolderBytes (Join-Path $winDir 'Minidump')) +
                (Get-FolderBytes (Join-Path $winDir 'LiveKernelReports'))
    inetcache = Get-FolderBytes (Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\INetCache')
    prefetch  = Get-FolderBytes (Join-Path $winDir 'Prefetch')
}

# ---------------------------------------------------------------- state
$startupCount = 0
try {
    $startupCount = @(Get-CimInstance Win32_StartupCommand).Count
} catch { }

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

$visualFx = 0
try {
    $vf = Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -Name 'VisualFXSetting'
    $visualFx = [int]$vf.VisualFXSetting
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
    startupCount = $startupCount
    disks        = $disks
    junk         = $junk
}

$json = $report | ConvertTo-Json -Depth 5 -Compress
$enc = New-Object System.Text.UTF8Encoding($false)
try {
    [System.IO.File]::WriteAllText($Out, $json, $enc)
} catch { }
