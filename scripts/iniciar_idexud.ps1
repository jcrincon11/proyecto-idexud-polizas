# Inicia IDEXUD con los DATOS REALES:
#   1. Enciende Docker Desktop si esta apagado y espera a que responda.
#   2. Levanta base, API, frontend y backup (docker compose up -d --build).
#   3. Espera a que la API y el frontend respondan.
#   4. Abre la aplicacion en el navegador.
# Si antes se uso el modo demo, esto vuelve a conectar la API a la base real.
# Lo usa el acceso directo "IDEXUD - Iniciar" del escritorio.

$Host.UI.RawUI.WindowTitle = 'IDEXUD - Iniciando'
. (Join-Path $PSScriptRoot '_comun.ps1')

# Por si la ventana heredo variables del modo demo
Remove-Item Env:IDEXUD_DB, Env:IDEXUD_MODO_DEMO -ErrorAction SilentlyContinue

Asegurar-Docker
$sistema = Levantar-Sistema
if ($sistema.Salud.modo_demo) { Salir-ConError 'La API sigue en modo demo; revisa docker compose config.' }

Escribir-Paso "Abriendo $($sistema.Url)"
Start-Process $sistema.Url

Write-Host "`nIDEXUD esta corriendo con los datos reales:" -ForegroundColor Green
Write-Host "   Aplicacion : $($sistema.Url)"
Write-Host '   API (docs) : http://localhost:8000/docs'
Write-Host "`nPara apagarlo usa el acceso directo 'IDEXUD - Detener'."
Write-Host 'Esta ventana se cierra sola en 10 segundos.'
Start-Sleep -Seconds 10
