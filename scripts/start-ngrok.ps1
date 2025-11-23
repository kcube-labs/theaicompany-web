# PowerShell script to start ngrok with configured domain
param(
    [ValidateSet('dev', 'prod')]
    [string]$Environment = 'prod',
    [int]$Port = 3000
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 Starting ngrok tunnel..." -ForegroundColor Cyan

# Check if ngrok.config.json exists
if (-not (Test-Path "ngrok.config.json")) {
    Write-Host "❌ ngrok.config.json not found" -ForegroundColor Red
    exit 1
}

# Read config
$config = Get-Content "ngrok.config.json" | ConvertFrom-Json

# Get active account
$activeAccount = $config.active_account
$account = $config.accounts.$activeAccount

if (-not $account) {
    Write-Host "❌ Active account '$activeAccount' not found in config" -ForegroundColor Red
    exit 1
}

# Get auth token
$authToken = $account.authtoken
if (-not $authToken) {
    Write-Host "❌ Auth token not found for account '$activeAccount'" -ForegroundColor Red
    exit 1
}

# Get domain
$domain = $null
if ($config.domains) {
    $domain = $config.domains.$Environment
}

if (-not $domain) {
    Write-Host "❌ Domain for environment '$Environment' not found" -ForegroundColor Red
    exit 1
}

Write-Host "📡 Environment: $Environment" -ForegroundColor Yellow
Write-Host "🌐 Domain: $domain" -ForegroundColor Yellow
Write-Host "🔌 Port: $Port" -ForegroundColor Yellow

# Kill any existing ngrok processes
Get-Process ngrok -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2

# Set auth token
$env:NGROK_AUTHTOKEN = $authToken

# Start ngrok
Write-Host "`n>>> Starting ngrok..." -ForegroundColor Cyan
$ngrokArgs = @(
    "http",
    $Port,
    "--domain",
    $domain,
    "--log",
    "stdout"
)

Start-Process -NoNewWindow -FilePath "ngrok.exe" -ArgumentList $ngrokArgs -PassThru

Write-Host "✅ ngrok started!" -ForegroundColor Green
Write-Host "🌐 Public URL: https://$domain" -ForegroundColor Cyan
Write-Host "📊 Dashboard: http://localhost:4040" -ForegroundColor Cyan
Write-Host "`nPress Ctrl+C to stop ngrok" -ForegroundColor Yellow

# Keep script running
try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
} catch {
    Write-Host "`n🛑 Stopping ngrok..." -ForegroundColor Yellow
    Get-Process ngrok -ErrorAction SilentlyContinue | Stop-Process -Force
}


