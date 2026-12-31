[CmdletBinding()]
param(
    [switch]$WithLocalAI,
    [string]$LocalModel = ""
)

$ErrorActionPreference = "Stop"
$deployDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$composeFile = Join-Path $deployDir "docker-compose.yml"
$envFile = Join-Path $deployDir ".env"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw "Docker CLI is not installed. Install Docker Desktop, then rerun this script."
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Engine is not running. Start Docker Desktop, then rerun this script."
}

if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $deployDir ".env.example") $envFile
}

function Set-EnvValue([string]$Name, [string]$Value) {
    $lines = @()
    if (Test-Path $envFile) { $lines = @(Get-Content -Path $envFile) }
    $pattern = "^" + [regex]::Escape($Name) + "="
    $lines = @($lines | Where-Object { $_ -notmatch $pattern })
    $lines += ($Name + "=" + $Value)
    [System.IO.File]::WriteAllLines($envFile, $lines, [System.Text.Encoding]::ASCII)
}

$existing = Get-Content -Path $envFile
$tokenLine = $existing | Where-Object { $_ -match "^VAIXLNS_API_TOKEN=(.+)$" } | Select-Object -First 1
if (-not $tokenLine) {
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    $token = [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
    Set-EnvValue "VAIXLNS_API_TOKEN" $token
} else {
    $token = ($tokenLine -split "=", 2)[1]
}

$arguments = @("compose", "--env-file", $envFile, "-f", $composeFile)
if ($WithLocalAI) {
    Set-EnvValue "VAIXLNS_LOCAL_LLM_BASE_URL" "http://ollama:11434"
    Set-EnvValue "VAIXLNS_LOCAL_LLM_ALLOWED_HOSTS" "ollama"
    if ($LocalModel) { Set-EnvValue "VAIXLNS_LOCAL_LLM_MODEL" $LocalModel }
    $arguments += @("--profile", "local-ai")
}
$arguments += @("up", "-d", "--build")

Push-Location $deployDir
try {
    & docker @arguments
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed with exit code $LASTEXITCODE" }
    if ($WithLocalAI -and $LocalModel) {
        & docker compose --env-file $envFile -f $composeFile --profile local-ai exec -T ollama ollama pull $LocalModel
        if ($LASTEXITCODE -ne 0) { throw "Local model download failed with exit code $LASTEXITCODE" }
    }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "VAIXLNS dashboard: http://127.0.0.1:8000/dashboard"
Write-Host "Health endpoint:    http://127.0.0.1:8000/health"
Write-Host "API token (paste into the dashboard token field):"
Write-Host $token
Write-Host ""
Write-Host "The service uses a persistent Docker volume and restart: unless-stopped."
Write-Host "The API is bound to localhost only; it is not publicly exposed."
