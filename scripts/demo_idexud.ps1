# Inicia IDEXUD en MODO DEMOSTRACION:
#   1. Copia la base real a una base aparte (idexud_polizas_demo). Cada vez
#      que se ejecuta, la copia se rehace desde cero con los datos actuales.
#   2. Conecta la API a esa copia (la base real no se toca).
#   3. Carga datos ficticios marcados como DEMO (polizas criticas, vencidas,
#      cartera, siniestros, anexos, semaforo de cobertura) y genera alertas.
#   4. Abre el navegador. La interfaz muestra un aviso de modo demo.
# En modo demo nunca se envian correos.
# Para volver a los datos reales: acceso directo "IDEXUD - Iniciar".

$Host.UI.RawUI.WindowTitle = 'IDEXUD - Modo demo'
. (Join-Path $PSScriptRoot '_comun.ps1')

$baseDemo = 'idexud_polizas_demo'

Asegurar-Docker

Escribir-Paso 'Encendiendo la base de datos...'
Push-Location $backend
try {
    docker compose up -d --wait postgres
    if ($LASTEXITCODE -ne 0) { Salir-ConError 'No arranco la base de datos.' }

    Escribir-Paso "Copiando la base real a '$baseDemo' (la real no se modifica)..."
    $copia = 'set -e; ' +
             "dropdb -U `"`$POSTGRES_USER`" --if-exists --force $baseDemo; " +
             "createdb -U `"`$POSTGRES_USER`" -T template0 $baseDemo; " +
             'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/idexud_copia_demo.sql; ' +
             "psql -q -v ON_ERROR_STOP=1 -U `"`$POSTGRES_USER`" -d $baseDemo -f /tmp/idexud_copia_demo.sql > /dev/null; " +
             'rm -f /tmp/idexud_copia_demo.sql'
    docker compose exec -T postgres sh -c $copia
    if ($LASTEXITCODE -ne 0) { Salir-ConError 'No se pudo copiar la base.' }
    Write-Host '   Copia lista.' -ForegroundColor Green
} finally { Pop-Location }

# La API usa la copia; postgres y backup siguen con la base real.
$env:IDEXUD_DB = $baseDemo
$env:IDEXUD_MODO_DEMO = 'true'
$sistema = Levantar-Sistema
if (-not $sistema.Salud.modo_demo) { Salir-ConError 'La API no quedo en modo demo; no se cargan datos ficticios.' }

Escribir-Paso 'Cargando datos ficticios...'
Push-Location $backend
try {
    docker compose exec -T api python -m app.demo.cargar
    if ($LASTEXITCODE -ne 0) { Salir-ConError 'Fallo la carga de datos ficticios.' }
} finally { Pop-Location }

Escribir-Paso "Abriendo $($sistema.Url)"
Start-Process $sistema.Url

Write-Host "`nIDEXUD esta en MODO DEMO (copia con datos ficticios):" -ForegroundColor Yellow
Write-Host "   Aplicacion : $($sistema.Url)"
Write-Host "`nPara volver a los datos reales usa 'IDEXUD - Iniciar'."
Write-Host 'Esta ventana se cierra sola en 15 segundos.'
Start-Sleep -Seconds 15
