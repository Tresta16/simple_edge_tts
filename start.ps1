$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$ConfigPath = Join-Path $ProjectRoot "config\app.yml"
$FrontendRoot = Join-Path $ProjectRoot "frontend"
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$VitePath = Join-Path $FrontendRoot "node_modules\vite\bin\vite.js"
$NpmCommand = "npm.cmd"

function Read-AppConfigValue {
    param(
        [string] $Key,
        [string] $DefaultValue
    )

    if (-not (Test-Path -LiteralPath $ConfigPath)) {
        return $DefaultValue
    }

    foreach ($line in Get-Content -LiteralPath $ConfigPath) {
        if ($line -match "^\s*$([regex]::Escape($Key))\s*:\s*(.+?)\s*(#.*)?$") {
            return $matches[1].Trim().Trim('"').Trim("'")
        }
    }

    return $DefaultValue
}

function Assert-FileExists {
    param(
        [string] $Path,
        [string] $InstallHint
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Missing required file: ${Path}. ${InstallHint}"
    }
}

function Wait-BackendReady {
    param(
        $BackendProcess,
        [string] $HealthUrl,
        [int] $TimeoutSeconds
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)

    while ((Get-Date) -lt $deadline) {
        $BackendProcess.Refresh()

        if ($BackendProcess.HasExited) {
            throw "Backend process stopped with exit code $($BackendProcess.ExitCode)."
        }

        try {
            $health = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 2
            if ($health.status -eq "ok") {
                return
            }
        }
        catch {
            # Backend startup is asynchronous; retry until the configured timeout.
        }

        Start-Sleep -Milliseconds 500
    }

    throw "Backend did not become ready within $TimeoutSeconds seconds: $HealthUrl"
}

$BackendHost = Read-AppConfigValue -Key "backend_host" -DefaultValue "127.0.0.1"
$BackendPort = Read-AppConfigValue -Key "backend_port" -DefaultValue "38000"
$FrontendHost = Read-AppConfigValue -Key "frontend_host" -DefaultValue "127.0.0.1"
$FrontendPort = Read-AppConfigValue -Key "frontend_port" -DefaultValue "35173"
$DatabaseUrl = Read-AppConfigValue -Key "database_url" -DefaultValue "sqlite:///data/tts_app.db"
$RebuildFrontend = Read-AppConfigValue -Key "rebuild_on_start" -DefaultValue "true"
$BackendReadyTimeoutSeconds = [int](Read-AppConfigValue -Key "backend_ready_timeout_seconds" -DefaultValue "60")
$ApiBaseUrl = "http://${BackendHost}:${BackendPort}"
$FrontendOrigin = "http://${FrontendHost}:${FrontendPort}"
$BackendHealthUrl = "${ApiBaseUrl}/api/v1/health"

Assert-FileExists -Path $PythonPath -InstallHint "Run 'uv sync' first."
Assert-FileExists -Path $VitePath -InstallHint "Run 'npm install' in frontend first."

$previousDatabaseUrl = $env:TTS_DATABASE_URL
$previousFrontendOrigins = $env:TTS_FRONTEND_ORIGINS
$previousApiBaseUrl = $env:VITE_API_BASE_URL

$env:TTS_DATABASE_URL = $DatabaseUrl
$env:TTS_FRONTEND_ORIGINS = "[`"${FrontendOrigin}`"]"
$env:VITE_API_BASE_URL = $ApiBaseUrl

if ($RebuildFrontend -eq "true") {
    Write-Host "Building frontend with VITE_API_BASE_URL=${ApiBaseUrl}"
    & $NpmCommand --prefix $FrontendRoot run build
}

Write-Host "Starting backend: ${ApiBaseUrl}"
$backendProcess = Start-Process `
    -FilePath $PythonPath `
    -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", $BackendHost, "--port", $BackendPort) `
    -WorkingDirectory $ProjectRoot `
    -NoNewWindow `
    -PassThru

Write-Host "Waiting for backend health check: ${BackendHealthUrl}"
Wait-BackendReady -BackendProcess $backendProcess -HealthUrl $BackendHealthUrl -TimeoutSeconds $BackendReadyTimeoutSeconds
Write-Host "Backend is ready."

Write-Host "Starting frontend preview: ${FrontendOrigin}"
$frontendProcess = Start-Process `
    -FilePath "node" `
    -ArgumentList @($VitePath, "preview", "--host", $FrontendHost, "--port", $FrontendPort, "--strictPort") `
    -WorkingDirectory $FrontendRoot `
    -NoNewWindow `
    -PassThru

try {
    Write-Host "Backend:  ${ApiBaseUrl}"
    Write-Host "Frontend: ${FrontendOrigin}"
    Write-Host "Press Ctrl+C to stop both processes."

    while ($true) {
        $backendProcess.Refresh()
        $frontendProcess.Refresh()

        if ($backendProcess.HasExited) {
            throw "Backend process stopped with exit code $($backendProcess.ExitCode)."
        }

        if ($frontendProcess.HasExited) {
            throw "Frontend process stopped with exit code $($frontendProcess.ExitCode)."
        }

        Start-Sleep -Milliseconds 500
    }
}
finally {
    Write-Host "Stopping production preview processes..."
    Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
    $env:TTS_DATABASE_URL = $previousDatabaseUrl
    $env:TTS_FRONTEND_ORIGINS = $previousFrontendOrigins
    $env:VITE_API_BASE_URL = $previousApiBaseUrl
}
