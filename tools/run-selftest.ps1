# Runs Zyoon's --selftest with a hard timeout and publishes the whole result as
# GitHub annotations, so a hang or a 500 on a Windows runner is always visible even
# when the raw job log cannot be downloaded.
#
# Usage (inside a pwsh step):
#   . ./tools/run-selftest.ps1
#   $code = Invoke-SelfTest -Exe "dist\Zyoon-debug.exe" -Arguments @("--selftest") -Seconds 300

function Write-Annotations {
    param([string]$Flat, [string]$Title)

    # GitHub caps the number of annotations per step, so ship the report as a few
    # numbered chunks and keep one error for the overall verdict.
    $size = 3500
    $index = 0
    $total = [Math]::Max(1, [Math]::Ceiling($Flat.Length / $size))
    for ($offset = 0; $offset -lt $Flat.Length -and $index -lt 8; $offset += $size) {
        $index++
        $len = [Math]::Min($size, $Flat.Length - $offset)
        $chunk = $Flat.Substring($offset, $len)
        $chunk = $chunk -replace '%', '%25' -replace "`r", '' -replace "`n", ' | '
        Write-Host "::notice title=$Title ($index/$total)::$chunk"
    }
}

function Invoke-SelfTest {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [string[]]$Arguments = @(),
        [int]$Seconds = 300,
        [string]$TempRoot = $env:RUNNER_TEMP
    )
    if (-not $TempRoot) { $TempRoot = [System.IO.Path]::GetTempPath() }

    $outFile = Join-Path $TempRoot "selftest-stdout.txt"
    $errFile = Join-Path $TempRoot "selftest-stderr.txt"
    Remove-Item $outFile, $errFile -ErrorAction SilentlyContinue

    # The self-test appends every finished check to its own log as it runs, so a
    # frozen process still leaves a breadcrumb of the exact call that hung.
    $dataRoots = @()
    if ($env:ZYOON_DATA) { $dataRoots += $env:ZYOON_DATA }
    if ($env:LOCALAPPDATA) { $dataRoots += (Join-Path $env:LOCALAPPDATA "Zyoon") }
    $dataRoots += (Join-Path (Get-Location) "data")
    $liveFiles = @()
    foreach ($root in $dataRoots) {
        $live = Join-Path $root "logs\selftest.txt"
        Remove-Item $live -ErrorAction SilentlyContinue
        $liveFiles += $live
    }

    Write-Host "::notice title=selftest-start::running $Exe $($Arguments -join ' ') (limit ${Seconds}s)"

    $proc = Start-Process -FilePath $Exe -ArgumentList $Arguments -NoNewWindow -PassThru `
        -RedirectStandardOutput $outFile -RedirectStandardError $errFile

    $hung = $false
    if (-not $proc.WaitForExit($Seconds * 1000)) {
        $hung = $true
        try { & taskkill /PID $proc.Id /T /F 2>&1 | Out-Null } catch { }
        $proc.WaitForExit(15000) | Out-Null
        Write-Host "::warning title=selftest-hang::still running after ${Seconds}s — killed it"
    }
    $code = 124
    if (-not $hung) { $code = $proc.ExitCode }

    $chunks = @()
    foreach ($f in @($outFile, $errFile)) {
        if (Test-Path $f) {
            $raw = Get-Content $f -Raw -ErrorAction SilentlyContinue
            if ($raw) { $chunks += $raw.TrimEnd() }
        }
    }
    foreach ($f in $liveFiles) {
        if (Test-Path $f) {
            $raw = Get-Content $f -Raw -ErrorAction SilentlyContinue
            if ($raw) { $chunks += "--- live log: $f ---"; $chunks += $raw.TrimEnd() }
        }
    }

    $text = ($chunks -join "`n")
    if (-not $text) { $text = "(no output at all - the exe produced nothing)" }
    Write-Host $text

    $head = if ($hung) { "TIMED OUT after ${Seconds}s — last finished check below — " } else { "" }
    $flat = $head + (($text -split "`r?`n" | Where-Object { $_.Trim() -ne "" }) -join " | ")

    if ($code -ne 0) {
        Write-Host "::error title=selftest-FAILED (exit $code)::see the chunked notices above"
    } else {
        Write-Host "::notice title=selftest-PASSED::all checks green"
    }
    Write-Annotations -Flat $flat -Title "selftest-output"

    return [int]$code
}
