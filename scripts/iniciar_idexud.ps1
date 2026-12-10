# Inicia todo el sistema IDEXUD con un clic:
#   1. Enciende Docker Desktop si esta apagado y espera a que responda.
#   2. Levanta base, API, frontend y backup (docker compose up -d --build).
#   3. Espera a que la API y el frontend respondan.
#   4. Abre la aplicacion en el navegador.
# Lo usa el acceso directo "IDEXUD - Iniciar" del escritorio.

# Sin 'Stop' global: en PowerShell 5.1 convierte en error cualquier texto que
# docker escriba en stderr (aunque funcione). Los fallos se revisan con $LASTEXITCODE.
$Host.UI.RawUI.WindowTitle = 'IDEXUD - Iniciando'

$raiz    = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $raiz 'idexud-backend'
$dockerExe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'

function Escribir-Paso($texto) { Write-Host "`n>> $texto" -ForegroundColor Cyan }
function Salir-ConError($texto) {
    Write-Host "`nERROR: $texto" -ForegroundColor Red
    Read-Host 'Presiona Enter para cerrar'
    exit 1
}
function Docker-Listo {
    cmd /c "docker info >nul 2>&1"
    return ($LASTEXITCODE -eq 0)
}
function Esperar-Url($url, $segundos) {
    $limite = (Get-Date).AddSeconds($segundos)
    while ((Get-Date) -lt $limite) {
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5
            if ($r.StatusCode -eq 200) { return $true }
        } catch { }
        Start-Sleep -Seconds 3
    }
    return $false
}

# Puerto del frontend: se lee de idexud-backend\.env (WEB_PORT), por defecto 8080
$webPort = '8080'
$envFile = Join-Path $backend '.env'
if (Test-Path $envFile) {
    $linea = Select-String -Path $envFile -Pattern '^\s*WEB_PORT\s*=\s*(\d+)' | Select-Object -Last 1
    if ($linea) { $webPort = $linea.Matches[0].Groups[1].Value }
}
$urlWeb = "http://localhost:$webPort"
$urlApi = 'http://localhost:8000/health'

# 1. Docker
Escribir-Paso 'Revisando Docker Desktop...'
if (-not (Docker-Listo)) {
    if (-not (Test-Path $dockerExe)) { Salir-ConError "No se encontro Docker Desktop en $dockerExe" }
    Write-Host '   Docker esta apagado; encendiendolo (puede tardar 1-2 minutos)...'
    Start-Process $dockerExe
    $limite = (Get-Date).AddMinutes(4)
    while (-not (Docker-Listo)) {
        if ((Get-Date) -gt $limite) { Salir-ConError 'Docker Desktop no respondio en 4 minutos.' }
        Start-Sleep -Seconds 5
        Write-Host '.' -NoNewline
    }
    Write-Host ''
}
Write-Host '   Docker listo.' -ForegroundColor Green

# 2. Contenedores
Escribir-Paso 'Levantando base de datos, API, frontend y backup...'
Push-Location $backend
try {
    docker compose up -d --build
    if ($LASTEXITCODE -ne 0) { Salir-ConError 'docker compose up fallo. Revisa los mensajes de arriba.' }
} finally { Pop-Location }

# 3. Salud
Escribir-Paso 'Esperando a que la API responda (aplica migraciones al arrancar)...'
if (-not (Esperar-Url $urlApi 180)) {
    Salir-ConError "La API no respondio en $urlApi. Ver: docker compose logs api"
}
Write-Host '   API lista.' -ForegroundColor Green

Escribir-Paso 'Esperando al frontend...'
if (-not (Esperar-Url $urlWeb 120)) {
    Salir-ConError "El frontend no respondio en $urlWeb. Ver: docker compose logs web"
}
Write-Host '   Frontend listo.' -ForegroundColor Green

# 4. Navegador
Escribir-Paso "Abriendo $urlWeb"
Start-Process $urlWeb

Write-Host "`nIDEXUD esta corriendo:" -ForegroundColor Green
Write-Host "   Aplicacion : $urlWeb"
Write-Host '   API (docs) : http://localhost:8000/docs'
Write-Host "`nPara apagarlo usa el acceso directo 'IDEXUD - Detener'."
Write-Host 'Esta ventana se cierra sola en 10 segundos.'
Start-Sleep -Seconds 10
