param([switch]$Gpu)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$bridgePidFile = Join-Path $PSScriptRoot ".explorer-bridge.pid"
$bridgeRunning = $false
if (Test-Path $bridgePidFile) {
    $savedPid = Get-Content $bridgePidFile -ErrorAction SilentlyContinue
    if ($savedPid -and (Get-Process -Id $savedPid -ErrorAction SilentlyContinue)) { $bridgeRunning = $true }
}
if (-not $bridgeRunning) {
    $bridge = Start-Process powershell.exe -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "explorer-bridge.ps1")) -WindowStyle Hidden -PassThru
    Set-Content -Path $bridgePidFile -Value $bridge.Id
}
$files = @("-f", "compose.yaml", "-f", "compose.windows.yaml")
if ($Gpu) { $files += @("-f", "compose.gpu.yaml") }
docker compose @files up --build -d
Write-Host "MinerU Archival GUI is starting at http://localhost:8090" -ForegroundColor Green
Start-Process "http://localhost:8090"
