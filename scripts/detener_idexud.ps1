# Detiene los contenedores de IDEXUD (los datos se conservan en los volumenes).
# Lo usa el acceso directo "IDEXUD - Detener" del escritorio.

$Host.UI.RawUI.WindowTitle = 'IDEXUD - Deteniendo'
$backend = Join-Path (Split-Path -Parent $PSScriptRoot) 'idexud-backend'

cmd /c "docker info >nul 2>&1"
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Docker no esta corriendo; no hay nada que detener.' -ForegroundColor Yellow
} else {
    Write-Host '>> Deteniendo base, API, frontend y backup...' -ForegroundColor Cyan
    Push-Location $backend
    # --profile herramientas incluye pgAdmin, que no esta en el perfil normal
    docker compose --profile herramientas stop
    Pop-Location
    Write-Host 'IDEXUD detenido. Los datos se conservan.' -ForegroundColor Green
}
Start-Sleep -Seconds 4
