[CmdletBinding()]
param(
    [string]$MySqlServiceName = "MySQL80",
    [switch]$NoBrowser
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendRoot = Join-Path $ProjectRoot "backend"
$TempRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$RuntimeDir = [System.IO.Path]::GetFullPath((Join-Path $TempRoot "2024-se-49-local-stack"))
$StatePath = Join-Path $RuntimeDir "processes.json"
$RunStamp = Get-Date -Format "yyyyMMdd-HHmmss"

if (-not $RuntimeDir.StartsWith($TempRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Runtime directory must stay under the system temporary directory."
}
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
    throw "Python virtual environment was not found at $PythonPath"
}

New-Item -ItemType Directory -Path $RuntimeDir -Force | Out-Null

function Test-HttpEndpoint {
    param([Parameter(Mandatory = $true)][string]$Uri)

    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $Uri -TimeoutSec 3
        return $response.StatusCode -ge 200 -and $response.StatusCode -lt 400
    }
    catch {
        return $false
    }
}

function Test-BackendDatabaseConnection {
    try {
        $body = @{
            username = "__local_stack_healthcheck__"
            password = "not-a-real-password"
        } | ConvertTo-Json -Compress
        $response = Invoke-RestMethod `
            -Uri "http://localhost:8081/api/user/login" `
            -Method Post `
            -ContentType "application/json" `
            -Body $body `
            -TimeoutSec 5
        return [string]$response.message -eq "Invalid username or password"
    }
    catch {
        return $false
    }
}

function Wait-HttpEndpoint {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][System.Diagnostics.Process]$Process,
        [int]$TimeoutSeconds = 120
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-HttpEndpoint -Uri $Uri) {
            return
        }
        $Process.Refresh()
        if ($Process.HasExited) {
            throw "$Name exited before its health check passed."
        }
        Start-Sleep -Seconds 1
    }
    throw "$Name did not become healthy within $TimeoutSeconds seconds."
}

function Set-DefaultEnvironmentVariable {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Value
    )

    $currentValue = [Environment]::GetEnvironmentVariable($Name, "Process")
    if ([string]::IsNullOrWhiteSpace($currentValue)) {
        Set-Item -Path "Env:$Name" -Value $Value
    }
}

function Import-ProjectDotEnv {
    $envPath = Join-Path $ProjectRoot ".env"
    if (-not (Test-Path -LiteralPath $envPath -PathType Leaf)) {
        return
    }

    $pythonCode = 'import json, sys; from dotenv import dotenv_values; print(json.dumps({k: v for k, v in dotenv_values(sys.argv[1]).items() if v is not None}))'
    $dotenvJson = & $PythonPath -c $pythonCode $envPath
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to read $envPath with python-dotenv."
    }

    $dotenvValues = $dotenvJson | ConvertFrom-Json
    foreach ($property in $dotenvValues.PSObject.Properties) {
        $currentValue = [Environment]::GetEnvironmentVariable($property.Name, "Process")
        if ([string]::IsNullOrWhiteSpace($currentValue)) {
            Set-Item -Path "Env:$($property.Name)" -Value ([string]$property.Value)
        }
    }
}

function ConvertFrom-LocalSecureString {
    param([Parameter(Mandatory = $true)][Security.SecureString]$SecureValue)

    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureValue)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

function Resolve-MavenCommand {
    foreach ($name in @("mvn.cmd", "mvn")) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($null -ne $command) {
            return $command.Source
        }
    }

    $wrapperDists = Join-Path $HOME ".m2\wrapper\dists"
    if (Test-Path -LiteralPath $wrapperDists -PathType Container) {
        $candidate = Get-ChildItem -Path $wrapperDists -Recurse -Filter "mvn.cmd" -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending |
            Select-Object -First 1
        if ($null -ne $candidate) {
            return $candidate.FullName
        }
    }

    $projectWrapper = Join-Path $BackendRoot "mvnw.cmd"
    if (Test-Path -LiteralPath $projectWrapper -PathType Leaf) {
        return $projectWrapper
    }

    throw "Maven was not found. Install Maven 3.9+ or run the project wrapper once."
}

$previousState = $null
if (Test-Path -LiteralPath $StatePath -PathType Leaf) {
    try {
        $previousState = Get-Content -Raw -Encoding UTF8 -LiteralPath $StatePath | ConvertFrom-Json
    }
    catch {
        Write-Warning "Ignoring an unreadable previous process state file."
    }
}

function Get-PreviousManagedEntry {
    param([Parameter(Mandatory = $true)][string]$Name)

    if ($null -eq $previousState -or $null -eq $previousState.services) {
        return $null
    }
    foreach ($entry in @($previousState.services)) {
        if ($entry.name -ne $Name -or -not $entry.startedByScript) {
            continue
        }
        $process = Get-Process -Id ([int]$entry.pid) -ErrorAction SilentlyContinue
        if ($null -eq $process) {
            continue
        }
        try {
            $savedStart = [DateTime]::Parse([string]$entry.startTimeUtc).ToUniversalTime()
            $actualStart = $process.StartTime.ToUniversalTime()
            if ([Math]::Abs(($savedStart - $actualStart).TotalSeconds) -lt 2) {
                return $entry
            }
        }
        catch {
            continue
        }
    }
    return $null
}

$ServiceStates = New-Object System.Collections.ArrayList

function Save-ProcessState {
    $state = [ordered]@{
        projectRoot = $ProjectRoot
        updatedAtUtc = (Get-Date).ToUniversalTime().ToString("o")
        services = @($ServiceStates)
    }
    $state | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $StatePath -Encoding UTF8
}

function Add-ExternalServiceState {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$HealthUri
    )

    $previousEntry = Get-PreviousManagedEntry -Name $Name
    if ($null -ne $previousEntry) {
        [void]$ServiceStates.Add($previousEntry)
        Write-Host "[ok] $Name is already running and is managed by this script."
        return
    }

    [void]$ServiceStates.Add([pscustomobject]@{
        name = $Name
        healthUri = $HealthUri
        startedByScript = $false
    })
    Write-Host "[ok] $Name is already running externally; it will not be stopped by stop_all_local.ps1."
}

function Start-ManagedService {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$HealthUri,
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$ArgumentList,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [int]$TimeoutSeconds = 120
    )

    if (Test-HttpEndpoint -Uri $HealthUri) {
        Add-ExternalServiceState -Name $Name -HealthUri $HealthUri
        Save-ProcessState
        return
    }

    $previousEntry = Get-PreviousManagedEntry -Name $Name
    if ($null -ne $previousEntry) {
        throw "$Name has a managed process but its health check is failing. Run stop_all_local.ps1 first."
    }

    $stdoutPath = Join-Path $RuntimeDir "$RunStamp-$Name.out.log"
    $stderrPath = Join-Path $RuntimeDir "$RunStamp-$Name.err.log"
    Write-Host "[start] $Name"
    $process = Start-Process `
        -FilePath $FilePath `
        -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory `
        -WindowStyle Hidden `
        -RedirectStandardOutput $stdoutPath `
        -RedirectStandardError $stderrPath `
        -PassThru

    $process.Refresh()
    $entry = [pscustomobject]@{
        name = $Name
        healthUri = $HealthUri
        startedByScript = $true
        pid = $process.Id
        startTimeUtc = $process.StartTime.ToUniversalTime().ToString("o")
        stdout = $stdoutPath
        stderr = $stderrPath
    }
    [void]$ServiceStates.Add($entry)
    Save-ProcessState

    try {
        Wait-HttpEndpoint -Name $Name -Uri $HealthUri -Process $process -TimeoutSeconds $TimeoutSeconds
        Write-Host "[ok] $Name passed its health check."
    }
    catch {
        Write-Warning "$Name failed to start. Logs: $stdoutPath and $stderrPath"
        throw
    }
}

Import-ProjectDotEnv

Set-DefaultEnvironmentVariable -Name "OPENAI_BASE_URL" -Value "https://api.deepseek.com/v1"
Set-DefaultEnvironmentVariable -Name "HR_AGENT_INTENT_LLM_ENABLED" -Value "1"
Set-DefaultEnvironmentVariable -Name "HR_AGENT_INTENT_MODEL" -Value "deepseek-chat"
Set-DefaultEnvironmentVariable -Name "HR_AGENT_PARSE_LLM_ENABLED" -Value "1"
Set-DefaultEnvironmentVariable -Name "HR_AGENT_PARSE_MODEL" -Value "deepseek-chat"
Set-DefaultEnvironmentVariable -Name "HR_AGENT_RAG_MODEL" -Value "deepseek-chat"
Set-DefaultEnvironmentVariable -Name "DASHSCOPE_API_BASE" -Value "https://dashscope.aliyuncs.com/compatible-mode/v1"
Set-DefaultEnvironmentVariable -Name "SPRING_DATASOURCE_URL" -Value "jdbc:mysql://127.0.0.1:3306/hr_agent?useUnicode=true&characterEncoding=utf-8&serverTimezone=Asia/Shanghai"
Set-DefaultEnvironmentVariable -Name "SPRING_DATASOURCE_USERNAME" -Value "root"
Set-DefaultEnvironmentVariable -Name "FRONTEND_BACKEND_BASE_URL" -Value "http://localhost:8081"
Set-DefaultEnvironmentVariable -Name "FRONTEND_AI_SERVICE_URL" -Value "http://localhost:8000"

$mysqlService = Get-Service -Name $MySqlServiceName -ErrorAction SilentlyContinue
if ($null -eq $mysqlService) {
    throw "Windows service $MySqlServiceName was not found."
}
if ($mysqlService.Status -ne "Running") {
    Write-Host "[start] $MySqlServiceName"
    try {
        Start-Service -Name $MySqlServiceName
        (Get-Service -Name $MySqlServiceName).WaitForStatus("Running", (New-TimeSpan -Seconds 30))
    }
    catch {
        throw "Unable to start $MySqlServiceName. Run PowerShell as Administrator and try again."
    }
}
Write-Host "[ok] $MySqlServiceName is running."

if ([string]::IsNullOrWhiteSpace($env:OPENAI_API_KEY)) {
    Write-Warning "OPENAI_API_KEY is missing. Agent health can pass, but LLM requests will fail."
}
if ([string]::IsNullOrWhiteSpace($env:DASHSCOPE_API_KEY)) {
    Write-Warning "DASHSCOPE_API_KEY is missing. Vector RAG will not be fully available."
}

Start-ManagedService `
    -Name "agent" `
    -HealthUri "http://localhost:8000/health" `
    -FilePath $PythonPath `
    -ArgumentList @("-m", "uvicorn", "agent_workflow.backend.agent.api:app", "--host", "0.0.0.0", "--port", "8000") `
    -WorkingDirectory $ProjectRoot `
    -TimeoutSeconds 90

if (-not (Test-HttpEndpoint -Uri "http://localhost:8081/v3/api-docs")) {
    if ([string]::IsNullOrWhiteSpace($env:SPRING_DATASOURCE_PASSWORD)) {
        $securePassword = Read-Host "MySQL password for $($env:SPRING_DATASOURCE_USERNAME)" -AsSecureString
        $plainPassword = ConvertFrom-LocalSecureString -SecureValue $securePassword
        if ([string]::IsNullOrWhiteSpace($plainPassword)) {
            throw "A MySQL password is required to start the backend."
        }
        $env:SPRING_DATASOURCE_PASSWORD = $plainPassword
        $plainPassword = $null
    }

    $mavenCommand = Resolve-MavenCommand
    $escapedMavenCommand = $mavenCommand.Replace("'", "''")
    $backendCommand = "& '$escapedMavenCommand' spring-boot:run"
    $encodedBackendCommand = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($backendCommand))
    $powershellPath = (Get-Command "powershell.exe").Source

    Start-ManagedService `
        -Name "backend" `
        -HealthUri "http://localhost:8081/v3/api-docs" `
        -FilePath $powershellPath `
        -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", $encodedBackendCommand) `
        -WorkingDirectory $BackendRoot `
        -TimeoutSeconds 180
}
else {
    Add-ExternalServiceState -Name "backend" -HealthUri "http://localhost:8081/v3/api-docs"
    Save-ProcessState
}

if (-not (Test-BackendDatabaseConnection)) {
    throw "Backend port 8081 is available, but its database login probe failed. Stop the existing backend and rerun this script with the correct SPRING_DATASOURCE_* values."
}
Write-Host "[ok] backend can query MySQL."

Start-ManagedService `
    -Name "frontend" `
    -HealthUri "http://localhost:8501/_stcore/health" `
    -FilePath $PythonPath `
    -ArgumentList @("-m", "streamlit", "run", "frontend/app.py", "--server.port", "8501", "--server.headless", "true", "--browser.gatherUsageStats", "false") `
    -WorkingDirectory $ProjectRoot `
    -TimeoutSeconds 90

Write-Host ""
Write-Host "Local stack is ready:"
Write-Host "  Agent:   http://localhost:8000/health"
Write-Host "  Backend: http://localhost:8081/swagger-ui/index.html"
Write-Host "  Frontend:http://localhost:8501/"
Write-Host "  Logs:    $RuntimeDir"

if (-not $NoBrowser) {
    Start-Process "http://localhost:8501/"
}
