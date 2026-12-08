param(
    [string]$Python = "",
    [switch]$SkipInstall
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Test-PythonCommand {
    param([string]$Command)

    try {
        $null = & $Command --version 2>$null
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

function Resolve-PythonCommand {
    if ($Python -and (Test-PythonCommand $Python)) {
        return $Python
    }

    if (Test-PythonCommand "python") {
        return "python"
    }

    if (Test-PythonCommand "py") {
        return "py"
    }

    $PyvenvConfig = Join-Path $ProjectRoot ".venv\pyvenv.cfg"
    if (Test-Path $PyvenvConfig) {
        $ExecutableLine = Get-Content $PyvenvConfig | Where-Object { $_ -like "executable = *" } | Select-Object -First 1
        if ($ExecutableLine) {
            $Executable = $ExecutableLine.Substring("executable = ".Length).Trim()
            if ((Test-Path $Executable) -and (Test-PythonCommand $Executable)) {
                return $Executable
            }
        }
    }

    throw "No usable Python command found. Install Python 3.10+ or rerun with -Python C:\path\to\python.exe."
}

function Test-Venv {
    $VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $VenvPython)) {
        return $false
    }

    try {
        $null = & $VenvPython --version 2>$null
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

$BasePython = Resolve-PythonCommand
$VenvPath = Join-Path $ProjectRoot ".venv"

if ((Test-Path $VenvPath) -and -not (Test-Venv)) {
    $Timestamp = Get-Date -Format "yyyyMMddHHmmss"
    $BackupPath = Join-Path $ProjectRoot ".venv.broken-$Timestamp"
    Rename-Item -LiteralPath $VenvPath -NewName (Split-Path -Leaf $BackupPath)
    Write-Host "Broken virtual environment moved to $BackupPath"
}

if (-not (Test-Path $VenvPath)) {
    & $BasePython -m venv .venv
}

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Venv)) {
    throw "Virtual environment was created but cannot run: $VenvPython"
}

if (-not $SkipInstall) {
    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to upgrade pip."
    }
    & $VenvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install project dependencies."
    }
}

& $VenvPython -c "import sys; print(sys.executable)"
