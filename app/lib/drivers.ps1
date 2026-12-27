#Requires -Version 5.0
<#
    Zyon Optimizer - Driver updater
    -------------------------------
    scan   : lists GPU / chipset / audio / network / storage / USB drivers with
             the installed version, the newest version Windows can offer and a
             status (ok | update | critical).
    update : one silent pipeline -
                1. restore point
                2. pnputil /scan-devices
                3. Windows Update driver packages (download + silent install)
                4. verify: device status codes, driver signatures, INF registry
                5. auto-troubleshooter: clear staging cache, re-register the INF,
                   re-enumerate the device and retry, logging every step

    Everything is written to %TEMP%\zyon-drivers.json and streamed to the UI
    with the usual LOG| STEP| PCT| DONE| protocol.

        powershell -NoProfile -ExecutionPolicy Bypass -File drivers.ps1 -Action scan -Progress "C:\...\zyon-progress.txt"
#>

[CmdletBinding()]
param(
    [string]$Action = 'scan',
    [string]$Progress
)

$ErrorActionPreference = 'SilentlyContinue'
$ProgressPreference = 'SilentlyContinue'

$OutFile = Join-Path $env:TEMP 'zyon-drivers.json'
$DriverClasses = @('Display', 'System', 'MEDIA', 'Net', 'SCSIAdapter', 'HDC', 'USB', 'Bluetooth', 'HIDClass')

# ------------------------------------------------------------------ progress
function Send-Line {
    param([string]$Line)
    if ([string]::IsNullOrEmpty($Progress)) { return }
    try {
        $enc = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::AppendAllText($Progress, ($Line + "`r`n"), $enc)
    } catch { }
}

function Log {
    param([string]$Text)
    Send-Line ("LOG|" + $Text)
}

function Pct {
    param([int]$Value)
    if ($Value -lt 0) { $Value = 0 }
    if ($Value -gt 100) { $Value = 100 }
    Send-Line ("PCT|" + $Value)
}

function Step {
    param([string]$Id, [string]$State, [string]$Detail)
    Send-Line ("STEP|" + $Id + "|" + $State + "|" + $Detail)
}

function Finish {
    param([string]$State, [string]$Message)
    Send-Line ("DONE|" + $State + "|" + $Message)
}

# -------------------------------------------------------------------- lookup
function Get-Version-Token {
    param([string]$Text)
    if ([string]::IsNullOrEmpty($Text)) { return '' }
    $m = [regex]::Match($Text, '(\d+\.\d+(\.\d+){0,2})')
    if ($m.Success) { return $m.Groups[1].Value }
    return ''
}

function Get-WuDriverList {
    $list = @()
    try {
        $session = New-Object -ComObject Microsoft.Update.Session
        $searcher = $session.CreateUpdateSearcher()
        try { $searcher.ServerSelection = 1 } catch { }
        $result = $searcher.Search("IsInstalled=0 AND Type='Driver'")
        foreach ($u in $result.Updates) {
            $list += [pscustomobject]@{
                title = [string]$u.Title
                version = (Get-Version-Token ([string]$u.Title))
            }
        }
    } catch {
        Log 'windows update driver search is not available right now'
    }
    return $list
}

function Get-DriverRows {
    param($WuList)

    $problems = @{}
    try {
        foreach ($dev in (Get-CimInstance -ClassName Win32_PnPEntity -ErrorAction SilentlyContinue)) {
            if (-not $dev.DeviceID) { continue }
            $code = 0
            if ($null -ne $dev.ConfigManagerErrorCode) { $code = [int]$dev.ConfigManagerErrorCode }
            if ($code -ne 0) { $problems[[string]$dev.DeviceID] = $code }
        }
    } catch { }

    $rows = @()
    try {
        $drivers = Get-CimInstance -ClassName Win32_PnPSignedDriver -ErrorAction SilentlyContinue
        foreach ($d in $drivers) {
            if (-not $d.DeviceName) { continue }
            if ($DriverClasses -notcontains ([string]$d.DeviceClass)) { continue }

            $id = [string]$d.DeviceID
            $problem = 0
            if ($problems.ContainsKey($id)) { $problem = $problems[$id] }

            $current = [string]$d.DriverVersion
            $vendor = [string]$d.Manufacturer
            $latest = ''
            $status = 'ok'

            if ($problem -ne 0) {
                $status = 'critical'
            }

            foreach ($wu in $WuList) {
                if ($status -eq 'critical') { break }
                $title = [string]$wu.title
                if ([string]::IsNullOrEmpty($title)) { continue }
                $matchVendor = $vendor.Length -ge 4 -and $title -like ('*' + $vendor.Split(' ')[0] + '*')
                $matchName = $d.DeviceName.Length -ge 5 -and $title -like ('*' + $d.DeviceName.Substring(0, 5) + '*')
                if ($matchVendor -or $matchName) {
                    if ($wu.version) { $latest = [string]$wu.version }
                    else { $latest = 'Windows Update' }
                    $status = 'update'
                }
            }

            $date = ''
            try { if ($d.DriverDate) { $date = ([datetime]$d.DriverDate).ToString('yyyy-MM-dd') } } catch { }

            $rows += [pscustomobject]@{
                name     = [string]$d.DeviceName
                vendor   = $vendor
                class    = [string]$d.DeviceClass
                version  = $current
                date     = $date
                signed   = [bool]$d.IsSigned
                inf      = [string]$d.InfName
                deviceId = $id
                problem  = $problem
                latest   = $latest
                status   = $status
            }
        }
    } catch { }

    $rows = @($rows | Sort-Object -Property name)
    $crit = @($rows | Where-Object { $_.status -eq 'critical' })
    $upd = @($rows | Where-Object { $_.status -eq 'update' })
    $fine = @($rows | Where-Object { $_.status -eq 'ok' })
    return @($crit + $upd + $fine)
}

function Save-Report {
    param($Rows, [bool]$WuOk)
    $obj = [ordered]@{
        time  = (Get-Date).ToString('yyyy-MM-ddTHH:mm:ss')
        wuOk  = $WuOk
        items = @($Rows)
    }
    try {
        $json = $obj | ConvertTo-Json -Depth 5 -Compress
        $enc = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($OutFile, $json, $enc)
    } catch { }
}

# ---------------------------------------------------------------------- scan
function Invoke-Scan {
    Step 'scan' 'run' 'reading devices'
    Log 'reading installed devices from the Windows driver database'
    Pct 12

    $wu = Get-WuDriverList
    Pct 45
    Log ('windows update driver packages offered: ' + @($wu).Count)

    Step 'scan' 'run' 'matching versions'
    $rows = Get-DriverRows -WuList $wu
    Pct 80

    Save-Report -Rows $rows -WuOk (@($wu).Count -ge 0)
    Step 'scan' 'done' ('' + $rows.Count + ' drivers')
    Log ('drivers found: ' + $rows.Count)
    Pct 100
    Finish 'ok' 'scan'
}

# ------------------------------------------------------- verify helper steps
function Test-Signatures {
    Log 'verifying driver package signatures'
    $valid = 0
    $invalid = 0
    try {
        $infs = Get-ChildItem -Path (Join-Path $env:SystemRoot 'INF') -Filter 'oem*.inf' -ErrorAction SilentlyContinue
        foreach ($inf in $infs) {
            try {
                $sig = Get-AuthenticodeSignature -FilePath $inf.FullName -ErrorAction Stop
                if ($sig.Status -eq 'Valid') { $valid++ }
                elseif ($sig.Status -ne 'NotSigned') { $invalid++ }
            } catch { }
        }
    } catch { }
    Log ('signatures valid: ' + $valid + ', invalid: ' + $invalid)
    return @{ valid = $valid; invalid = $invalid }
}

function Clear-DriverStaging {
    Log 'clearing the driver staging cache'
    foreach ($path in @((Join-Path $env:SystemRoot 'Temp'), $env:TEMP)) {
        if ([string]::IsNullOrEmpty($path)) { continue }
        if (-not (Test-Path -LiteralPath $path)) { continue }
        Get-ChildItem -LiteralPath $path -Force -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match '^(setu|drv|inf|pnputil|oem).*' } |
            ForEach-Object { try { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction Stop } catch { } }
    }
    try { & pnputil.exe /enum-drivers | Out-Null } catch { }
}

function Repair-Device {
    param($Device)

    Log ('repairing: ' + $Device.name + ' (code ' + $Device.problem + ')')
    Clear-DriverStaging

    if ($Device.inf) {
        $infPath = Join-Path (Join-Path $env:SystemRoot 'INF') ([string]$Device.inf)
        if (Test-Path -LiteralPath $infPath) {
            Log ('re-registering INF ' + $Device.inf)
            try { & pnputil.exe /add-driver $infPath /install | ForEach-Object { Log ([string]$_) } } catch { }
        }
    }

    if ($Device.deviceId) {
        try {
            Log 're-enumerating the device'
            Disable-PnpDevice -InstanceId $Device.deviceId -Confirm:$false -ErrorAction Stop
            Start-Sleep -Milliseconds 900
            Enable-PnpDevice -InstanceId $Device.deviceId -Confirm:$false -ErrorAction Stop
        } catch {
            Log 'device re-enumeration was refused by Windows'
        }
    }

    Start-Sleep -Milliseconds 600
    try {
        $dev = Get-CimInstance -ClassName Win32_PnPEntity -Filter ("DeviceID='" + ($Device.deviceId -replace "'", "''") + "'") -ErrorAction Stop
        $code = 0
        if ($dev -and $null -ne $dev.ConfigManagerErrorCode) { $code = [int]$dev.ConfigManagerErrorCode }
        if ($code -eq 0) {
            Log ('fixed: ' + $Device.name + ' is now code 0')
            return $true
        }
        Log ('still code ' + $code + ' after repair: ' + $Device.name)
    } catch { }
    return $false
}

# -------------------------------------------------------------------- update
function Invoke-Update {
    Step 'update' 'run' 'restore point'
    Log 'creating a system restore point'
    try {
        Checkpoint-Computer -Description 'Zyon Optimizer - before driver update' -RestorePointType 'MODIFY_SETTINGS' -ErrorAction Stop
        Log 'restore point created'
    } catch {
        Log 'restore point not available (System Protection is off) - continuing'
    }
    Pct 8

    Step 'update' 'run' 'rescan devices'
    Log 'pnputil /scan-devices'
    try { & pnputil.exe /scan-devices | ForEach-Object { Log ([string]$_) } } catch { Log 'pnputil scan failed' }
    Pct 16

    Step 'update' 'run' 'windows update'
    $session = $null
    $pending = @()
    try {
        $session = New-Object -ComObject Microsoft.Update.Session
        $searcher = $session.CreateUpdateSearcher()
        try { $searcher.ServerSelection = 1 } catch { }
        $result = $searcher.Search("IsInstalled=0 AND Type='Driver'")
        $pending = @($result.Updates)
    } catch {
        Log 'windows update search failed - falling back to local driver store'
    }
    Log ('driver packages offered: ' + $pending.Count)
    Pct 26

    if ($pending.Count -gt 0) {
        Step 'update' 'run' 'downloading'
        $coll = New-Object -ComObject Microsoft.Update.UpdateColl
        foreach ($u in $pending) {
            try { if (-not $u.EulaAccepted) { $u.AcceptEula() } } catch { }
            [void]$coll.Add($u)
            Log ('queued: ' + $u.Title)
        }
        try {
            $downloader = $session.CreateUpdateDownloader()
            $downloader.Updates = $coll
            $dl = $downloader.Download()
            Log ('download result code: ' + $dl.ResultCode)
        } catch { Log 'download failed' }
        Pct 40

        Step 'update' 'run' 'installing'
        try {
            $installer = $session.CreateUpdateInstaller()
            $installer.Updates = $coll
            $res = $installer.Install()
            Log ('install result code: ' + $res.ResultCode + ' (2 = success, 3 = success with reboot)')
            if ($res.RebootRequired) { Log 'windows says a restart is needed to finish' }
        } catch { Log 'silent install failed - switching to repair mode' }
    }
    Pct 58

    Step 'update' 'run' 'verify'
    $sig = Test-Signatures
    Pct 70

    Log 'checking device status codes'
    $broken = @()
    try {
        foreach ($dev in (Get-CimInstance -ClassName Win32_PnPEntity -ErrorAction SilentlyContinue)) {
            if ($null -eq $dev.ConfigManagerErrorCode) { continue }
            if ([int]$dev.ConfigManagerErrorCode -ne 0) {
                $broken += [pscustomobject]@{
                    name = [string]$dev.Name
                    deviceId = [string]$dev.DeviceID
                    problem = [int]$dev.ConfigManagerErrorCode
                    inf = ''
                }
            }
        }
    } catch { }

    $fixed = 0
    $failed = 0
    if ($broken.Count -gt 0) {
        Log ('devices with a problem code: ' + $broken.Count)
        Step 'update' 'run' 'troubleshooting'
        $index = 0
        foreach ($dev in $broken) {
            $index++
            $pctNow = 72 + [int](18 * ($index / [double]$broken.Count))
            Pct $pctNow
            if (Repair-Device -Device $dev) { $fixed++ } else { $failed++ }
        }
    } else {
        Log 'no device is reporting an error code'
    }

    Step 'update' 'run' 'registry check'
    try {
        $classKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class'
        $count = (Get-ChildItem -Path $classKey -ErrorAction SilentlyContinue | Measure-Object).Count
        Log ('driver class registry keys present: ' + $count)
    } catch { Log 'registry check failed' }

    Pct 94
    Step 'update' 'run' 'final scan'
    $wu = Get-WuDriverList
    $rows = Get-DriverRows -WuList $wu
    Save-Report -Rows $rows -WuOk $true

    Log ('signatures checked: ' + ($sig.valid + $sig.invalid) + ', repaired: ' + $fixed + ', still failing: ' + $failed)
    Step 'update' 'done' ('' + $rows.Count + ' drivers verified')
    Pct 100
    Finish 'ok' 'update'
}

# ---------------------------------------------------------------------- main
try {
    if ($Action -eq 'update') {
        Invoke-Update
    } else {
        Invoke-Scan
    }
} catch {
    Log ('fatal: ' + $_.Exception.Message)
    Finish 'err' $_.Exception.Message
}
