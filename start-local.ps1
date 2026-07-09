#!/usr/bin/env pwsh
# Start website + API + DB in Docker, chatbot from your LOCAL venv (no pip download in Docker).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$chatbotDir = Join-Path $PSScriptRoot "Cloud Nexus - Chatbot"
$venvPython = Join-Path $chatbotDir ".venv\Scripts\python.exe"
$venvPip = Join-Path $chatbotDir ".venv\Scripts\pip.exe"

function Test-DockerDaemon {
    docker info *> $null 2>&1
    return $LASTEXITCODE -eq 0
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker is not installed."
}
if (-not (Test-DockerDaemon)) {
    Write-Error "Docker Desktop is not running. Start it first."
}

# Create venv + install packages ONCE on your PC (not inside Docker)
if (-not (Test-Path $venvPython)) {
    Write-Host "Creating Python venv (one-time setup)..."
    Push-Location $chatbotDir
    python -m venv .venv
    & $venvPip install -r requirements.txt
    Pop-Location
    Write-Host "venv ready."
} else {
    Write-Host "Using existing venv at Cloud Nexus - Chatbot\.venv"
}

Write-Host ""
Write-Host "Starting Docker: database + API + frontend (no chatbot container)..."
$env:CHATBOT_SERVICE_URL = "http://host.docker.internal:8000"
docker compose up --build -d db api frontend

if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker failed. Run: docker compose logs"
}

# Start chatbot from local venv in a new window
Write-Host "Starting chatbot from local venv on port 8000..."
$chatbotCmd = "cd '$chatbotDir'; .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $chatbotCmd

Write-Host ""
Write-Host "Cloud Nexus is starting:"
Write-Host "  Website:  http://localhost:3000"
Write-Host "  API:      http://localhost:4000/health"
Write-Host "  Chatbot:  http://localhost:8000/health  (local venv — see new PowerShell window)"
Write-Host ""
Write-Host "Stop Docker:  docker compose down"
Write-Host "Stop chatbot: close the chatbot PowerShell window"
