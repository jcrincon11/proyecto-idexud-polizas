# Funciones compartidas por iniciar_idexud.ps1 y demo_idexud.ps1.
# Sin $ErrorActionPreference = 'Stop': en PowerShell 5.1 convierte en error
# cualquier texto que docker escriba en stderr. Se revisa $LASTEXITCODE.

$script:raiz      = Split-Path -Parent $PSScriptRoot
$script:backend   = Join-Path $raiz 'idexud-backend'
$script:dockerExe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'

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
            if ($r.StatusCode -eq 200) { return $r }
        } catch { }
        Start-Sleep -Seconds 3
    }
    return $null
}

# Puerto del frontend: idexud-backend\.env (WEB_PORT), por defecto 8080
function Leer-PuertoWeb {
    $envFile = Join-Path $backend '.env'
    if (Test-Path $envFile) {
        $linea = Select-String -Path $envFile -Pattern '^\s*WEB_PORT\s*=\s*(\d+)' | Select-Object -Last 1
        if ($linea) { return $linea.Matches[0].Groups[1].Value }
    }
    return '8080'
}

function Asegurar-Docker {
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
}

# Levanta todo con docker compose y espera a la API y al frontend.
function Levantar-Sistema {
    Escribir-Paso 'Levantando base de datos, API, frontend y backup...'
    Push-Location $backend
    try {
        docker compose up -d --build
        if ($LASTEXITCODE -ne 0) { Salir-ConError 'docker compose up fallo. Revisa los mensajes de arriba.' }
    } finally { Pop-Location }

    Escribir-Paso 'Esperando a que la API responda (aplica migraciones al arrancar)...'
    $salud = Esperar-Url 'http://localhost:8000/health' 180
    if (-not $salud) { Salir-ConError 'La API no respondio. Ver: docker compose logs api' }
    Write-Host '   API lista.' -ForegroundColor Green

    $url = "http://localhost:$(Leer-PuertoWeb)"
    Escribir-Paso 'Esperando al frontend...'
    if (-not (Esperar-Url $url 120)) { Salir-ConError "El frontend no respondio en $url. Ver: docker compose logs web" }
    Write-Host '   Frontend listo.' -ForegroundColor Green
    return @{ Url = $url; Salud = ($salud.Content | ConvertFrom-Json) }
}
