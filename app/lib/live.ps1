#Requires -Version 5.0
<#
    ZYOON Free Optimizer - lightweight live meter (runs every ~2s).
    Writes a small JSON document to -Out (UTF-8, no BOM).
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out
)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$cpuLoad = 0
$cpuName = ''
try {
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    if ($cpu) {
        $cpuLoad = [int]$cpu.LoadPercentage
        $cpuName = ([string]$cpu.Name).Trim()
    }
} catch { }

$ramTotal = [double]0
$ramFree = [double]0
$ramPct = 0
$uptimeHours = 0
try {
    $os = Get-CimInstance Win32_OperatingSystem
    if ($os) {
        $ramTotal = [double]$os.TotalVisibleMemorySize * 1024
        $ramFree = [double]$os.FreePhysicalMemory * 1024
        if ($ramTotal -gt 0) {
            $ramPct = [int]([Math]::Round((($ramTotal - $ramFree) / $ramTotal) * 100))
        }
        try { $uptimeHours = [Math]::Round(((Get-Date) - $os.LastBootUpTime).TotalHours, 1) } catch { }
    }
} catch { }

$disks = @()
try {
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
} catch { }

$report = [pscustomobject]@{
    time        = (Get-Date).ToString('s')
    cpuLoad     = $cpuLoad
    cpu         = $cpuName
    ramTotal    = $ramTotal
    ramFree     = $ramFree
    ramUsedPct  = $ramPct
    uptimeHours = $uptimeHours
    disks       = $disks
}

$json = $report | ConvertTo-Json -Depth 4 -Compress
$enc = New-Object System.Text.UTF8Encoding($false)
try {
    [System.IO.File]::WriteAllText($Out, $json, $enc)
} catch { }
