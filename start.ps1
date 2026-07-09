#!/usr/bin/env pwsh
# Start all Cloud Nexus services with one command (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Test-DockerDaemon {
    docker info *> $null 2>&1
    return $LASTEXITCODE -eq 0
}

function Start-DockerDesktop {
    $candidates = @(
        "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe",
        "${env:ProgramFiles(x86)}\Docker\Docker\Docker Desktop.exe"
    )
    foreach ($path in $candidates) {
        if (Test-Path $path) {
            Write-Host "Starting Docker Desktop..."
            Start-Process -FilePath $path | Out-Null
            return $true
        }
    }
    return $false
}

function Wait-DockerReady {
    param([int]$TimeoutSeconds = 180)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-DockerDaemon) { return $true }
        Write-Host "Waiting for Docker Desktop..."
        Start-Sleep -Seconds 5
    }
    return $false
}

function Read-DotEnvValue {
    param([string]$FilePath, [string]$Key)
    if (-not (Test-Path $FilePath)) { return $null }
    foreach ($line in Get-Content $FilePath) {
        if ($line -match "^\s*$([regex]::Escape($Key))\s*=\s*(.+?)\s*$") {
            return $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
    return $null
}

function Set-DotEnvValue {
    param([string]$FilePath, [string]$Key, [string]$Value)
    $lines = @()
    $found = $false
    if (Test-Path $FilePath) {
        foreach ($line in Get-Content $FilePath) {
            if ($line -match "^\s*$([regex]::Escape($Key))\s*=") {
                $lines += "$Key=$Value"
                $found = $true
            } else {
                $lines += $line
            }
        }
    }
    if (-not $found) { $lines += "$Key=$Value" }
    Set-Content -Path $FilePath -Value $lines -Encoding UTF8
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker is not installed. Install Docker Desktop first."
}

if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Copy-Item ".env.example" ".env"
        Write-Host "Created .env from .env.example"
    } else {
        Write-Error ".env file is missing. Create one in the project root first."
    }
}

# Sync GROQ key from chatbot .env if missing in root .env
$chatbotEnv = "Cloud Nexus - Chatbot\.env"
$rootGroq = Read-DotEnvValue ".env" "GROQ_API_KEY"
if (
    (Test-Path $chatbotEnv) -and
    ($null -eq $rootGroq -or $rootGroq -eq "")
) {
    $chatbotGroq = Read-DotEnvValue $chatbotEnv "GROQ_API_KEY"
    $chatbotModel = Read-DotEnvValue $chatbotEnv "GROQ_MODEL_NAME"
    if ($chatbotGroq) {
        Set-DotEnvValue ".env" "GROQ_API_KEY" $chatbotGroq
        Write-Host "Copied GROQ_API_KEY from Cloud Nexus - Chatbot\.env"
    }
    if ($chatbotModel) {
        Set-DotEnvValue ".env" "GROQ_MODEL_NAME" $chatbotModel
    }
}

if (-not (Read-DotEnvValue ".env" "NEXT_PUBLIC_CHATBOT_API_URL")) {
    Set-DotEnvValue ".env" "NEXT_PUBLIC_CHATBOT_API_URL" "http://localhost:8000"
}

if (-not (Test-DockerDaemon)) {
    Write-Host ""
    Write-Host "Docker Desktop is not running."
    if (-not (Start-DockerDesktop)) {
        Write-Error "Open Docker Desktop manually, wait until it is running, then run: .\start.ps1"
    }
    if (-not (Wait-DockerReady)) {
        Write-Error "Docker did not start in time. Open Docker Desktop and try again."
    }
    Write-Host "Docker is ready."
}

Write-Host ""
Write-Host "Choose startup mode:"
Write-Host "  [1] Local chatbot venv (recommended — no big Docker download)"
Write-Host "  [2] Full Docker (builds chatbot image — slow first time)"
Write-Host ""
$mode = Read-Host "Enter 1 or 2 (default 1)"
if ($mode -eq "" -or $mode -eq "1") {
    & "$PSScriptRoot\start-local.ps1"
    return
}

Write-Host ""
Write-Host "Starting full Docker stack (including chatbot image build)..."
Write-Host "First run can take 15-25 minutes."
Write-Host ""

$env:CHATBOT_SERVICE_URL = "http://chatbot:8000"
$env:DOCKER_BUILDKIT = "1"
docker compose --profile docker-chatbot up --build -d

if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed. Check logs with: docker compose logs"
}

Write-Host ""
Write-Host "Cloud Nexus is running:"
Write-Host "  Website:  http://localhost:3000"
Write-Host "  API:      http://localhost:4000/health"
Write-Host "  Chatbot:  http://localhost:8000/health"
Write-Host ""
Write-Host "Logs:  docker compose logs -f"
Write-Host "Stop:  docker compose down"
