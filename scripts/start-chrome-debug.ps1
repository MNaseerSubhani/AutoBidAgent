# Start Chrome with CDP for AutoBidAgent (local or Docker on the host).
# Usage: .\scripts\start-chrome-debug.ps1 [-NoKillExisting]

$ErrorActionPreference = "Stop"

param(
    [switch]$NoKillExisting
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$ProfileDir = Join-Path $ProjectRoot ".chrome-debug-profile"

$ChromePath = $env:CHROME_PATH
if ([string]::IsNullOrWhiteSpace($ChromePath)) {
    $ChromePath = Join-Path ${env:ProgramFiles} "Google\Chrome\Application\chrome.exe"
}
if (-not (Test-Path $ChromePath)) {
    $ChromePath = Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe"
}
if (-not (Test-Path $ChromePath)) {
    throw "Chrome not found. Install Google Chrome or set CHROME_PATH."
}

New-Item -ItemType Directory -Force -Path $ProfileDir | Out-Null

$chromeArgs = @(
    "--remote-debugging-port=9222",
    "--remote-debugging-address=0.0.0.0",
    "--user-data-dir=$ProfileDir"
)

Write-Host ""
Write-Host "Starting debug Chrome"
Write-Host "  Profile : $ProfileDir"
Write-Host "  CDP     : http://localhost:9222"
Write-Host "  Docker  : http://host.docker.internal:9222 (set in docker-compose.yml)"
Write-Host ""
Write-Host "Tip: Chrome must start with debug flags from a fresh process."
if (-not $NoKillExisting) {
    Write-Host "Stopping existing chrome.exe processes to ensure debug flags are applied..."
    Get-Process -Name "chrome" -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 1
} else {
    Write-Host "Skipping existing Chrome shutdown (-NoKillExisting was used)."
}
Write-Host ""

Start-Process -FilePath $ChromePath -ArgumentList $chromeArgs

Start-Sleep -Seconds 3

try {
    $version = Invoke-RestMethod -Uri "http://127.0.0.1:9222/json/version" -TimeoutSec 10
    Write-Host "CDP ready: $($version.Browser)"
    Write-Host "Open Freelancer in this Chrome window and log in (session is saved in .chrome-debug-profile)."
} catch {
    Write-Warning "Chrome started but CDP is not responding yet."
    Write-Warning "Check: http://localhost:9222/json/version (host) and restart this script if needed."
    Write-Warning "If Docker still cannot connect, allow inbound TCP 9222 on Windows Firewall."
}
