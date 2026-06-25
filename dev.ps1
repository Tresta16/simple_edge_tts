$ErrorActionPreference = "Stop"

$ProjectRoot = $PSScriptRoot
$FrontendRoot = Join-Path $ProjectRoot "frontend"
$BackendHost = "127.0.0.1"
$BackendPort = "38000"
$FrontendHost = "127.0.0.1"
$FrontendPort = "35173"
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$VitePath = Join-Path $FrontendRoot "node_modules\vite\bin\vite.js"
$ApiProxyTarget = "http://${BackendHost}:${BackendPort}"
$BackendHealthUrl = "${ApiProxyTarget}/api/v1/health"
$BackendReadyTimeoutSeconds = 60

function Assert-FileExists {
    param(
        [string] $Path,
        [string] $InstallHint
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Missing required file: ${Path}. ${InstallHint}"
    }
}

function Stop-ProjectProcessOnPort {
    param(
        [string] $Port
    )

    $connections = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue |
        Where-Object { $_.State -eq "Listen" }

    foreach ($connection in $connections) {
        $owningProcessId = $connection.OwningProcess
        $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $owningProcessId"

        if ($processInfo.CommandLine -like "*$ProjectRoot*") {
            Stop-Process -Id $owningProcessId -Force -ErrorAction SilentlyContinue
        }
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
            # The backend may not be listening yet during startup.
        }

        Start-Sleep -Milliseconds 500
    }

    throw "Backend did not become ready within $TimeoutSeconds seconds: $HealthUrl"
}

Assert-FileExists -Path $PythonPath -InstallHint "Run 'uv sync' first."
Assert-FileExists -Path $VitePath -InstallHint "Run 'npm install' in frontend first."

Write-Host "Starting backend: python -m uvicorn backend.app.main:app"
$backendProcess = Start-Process `
    -FilePath $PythonPath `
    -ArgumentList @("-m", "uvicorn", "backend.app.main:app", "--host", $BackendHost, "--port", $BackendPort) `
    -WorkingDirectory $ProjectRoot `
    -NoNewWindow `
    -PassThru

Write-Host "Waiting for backend health check: ${BackendHealthUrl}"
Wait-BackendReady -BackendProcess $backendProcess -HealthUrl $BackendHealthUrl -TimeoutSeconds $BackendReadyTimeoutSeconds
Write-Host "Backend is ready."

Write-Host "Starting frontend: node node_modules/vite/bin/vite.js"
$previousProxyTarget = $env:VITE_API_PROXY_TARGET
$env:VITE_API_PROXY_TARGET = $ApiProxyTarget
$frontendProcess = Start-Process `
    -FilePath "node" `
    -ArgumentList @($VitePath, "--host", $FrontendHost, "--port", $FrontendPort, "--strictPort") `
    -WorkingDirectory $FrontendRoot `
    -NoNewWindow `
    -PassThru
$env:VITE_API_PROXY_TARGET = $previousProxyTarget

try {
    Write-Host "Backend:  http://${BackendHost}:${BackendPort}"
    Write-Host "Frontend: http://${FrontendHost}:${FrontendPort}"
    Write-Host "Press Ctrl+C to stop both processes."

    while ($true) {
        if ($backendProcess.HasExited) {
            throw "Backend process stopped with exit code $($backendProcess.ExitCode)."
        }

        if ($frontendProcess.HasExited) {
            throw "Frontend process stopped with exit code $($frontendProcess.ExitCode)."
        }

        Start-Sleep -Milliseconds 500
        $backendProcess.Refresh()
        $frontendProcess.Refresh()
    }
}
finally {
    Write-Host "Stopping development processes..."
    Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
    Stop-ProjectProcessOnPort -Port $BackendPort
    Stop-ProjectProcessOnPort -Port $FrontendPort
}
