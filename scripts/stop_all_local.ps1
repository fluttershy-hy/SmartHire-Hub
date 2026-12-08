[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$TempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$RuntimeDir = [System.IO.Path]::GetFullPath((Join-Path $TempRoot "2024-se-49-local-stack"))
$StatePath = Join-Path $RuntimeDir "processes.json"

if (-not $RuntimeDir.StartsWith($TempRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Runtime directory must stay under the system temporary directory."
}
if (-not (Test-Path -LiteralPath $StatePath -PathType Leaf)) {
    Write-Host "No process state was found. Nothing managed by start_all_local.ps1 was stopped."
    exit 0
}

$state = Get-Content -Raw -Encoding UTF8 -LiteralPath $StatePath | ConvertFrom-Json
if ([System.IO.Path]::GetFullPath([string]$state.projectRoot) -ne $ProjectRoot) {
    throw "The process state belongs to a different project directory."
}

function Test-ProcessIdentity {
    param(
        [Parameter(Mandatory = $true)][System.Diagnostics.Process]$Process,
        [Parameter(Mandatory = $true)]$Entry
    )

    try {
        $savedStart = [DateTime]::Parse([string]$Entry.startTimeUtc).ToUniversalTime()
        $actualStart = $Process.StartTime.ToUniversalTime()
        return [Math]::Abs(($savedStart - $actualStart).TotalSeconds) -lt 2
    }
    catch {
        return $false
    }
}

$managedEntries = @($state.services) | Where-Object { $_.startedByScript }
$stopOrder = @("frontend", "backend", "agent")
$stoppedCount = 0

foreach ($name in $stopOrder) {
    $entry = $managedEntries | Where-Object { $_.name -eq $name } | Select-Object -First 1
    if ($null -eq $entry) {
        continue
    }

    $process = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
    if ($null -eq $process) {
        Write-Host "[skip] $name already stopped."
        continue
    }
    if (-not (Test-ProcessIdentity -Process $process -Entry $entry)) {
        Write-Warning "Skipped $name because PID $($entry.pid) no longer matches the recorded process."
        continue
    }

    Write-Host "[stop] $name (PID $($entry.pid))"
    & taskkill.exe /PID ([string]$entry.pid) /T /F | Out-Host
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "taskkill reported an error while stopping $name."
    }
    else {
        $stoppedCount += 1
    }
}

$stateFullPath = [System.IO.Path]::GetFullPath($StatePath)
if (-not $stateFullPath.StartsWith($RuntimeDir, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to remove a state file outside the runtime directory."
}
Remove-Item -LiteralPath $stateFullPath -Force

if ($stoppedCount -gt 0) {
    Write-Host "Stopped $stoppedCount script-managed service process tree(s)."
}
else {
    Write-Host "No script-managed services were running."
}
Write-Host "Services that were already running before the start script were left untouched."
Write-Host "Logs remain available at $RuntimeDir"
