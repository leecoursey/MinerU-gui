$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
docker compose down
$bridgePidFile = Join-Path $PSScriptRoot ".explorer-bridge.pid"
if (Test-Path $bridgePidFile) {
    $savedPid = Get-Content $bridgePidFile -ErrorAction SilentlyContinue
    if ($savedPid) { Stop-Process -Id $savedPid -ErrorAction SilentlyContinue }
    Remove-Item -LiteralPath $bridgePidFile -Force
}
