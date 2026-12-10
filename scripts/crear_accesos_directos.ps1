# Crea en el escritorio los accesos directos "IDEXUD - Iniciar", "IDEXUD - Demo" y "IDEXUD - Detener".
# Uso: powershell -ExecutionPolicy Bypass -File scripts\crear_accesos_directos.ps1

$escritorio = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$dockerIco = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'

$accesos = @(
    @{ Nombre = 'IDEXUD - Iniciar'; Script = 'iniciar_idexud.ps1'; Desc = 'Enciende Docker, base, API y frontend de IDEXUD y abre el navegador' },
    @{ Nombre = 'IDEXUD - Demo';    Script = 'demo_idexud.ps1';    Desc = 'Copia la base real, carga datos ficticios y abre IDEXUD en modo demostracion' },
    @{ Nombre = 'IDEXUD - Detener'; Script = 'detener_idexud.ps1'; Desc = 'Detiene los contenedores de IDEXUD' }
)

foreach ($a in $accesos) {
    $lnk = $shell.CreateShortcut((Join-Path $escritorio ($a.Nombre + '.lnk')))
    $lnk.TargetPath = $ps
    $lnk.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot $a.Script) + '"'
    $lnk.WorkingDirectory = Split-Path -Parent $PSScriptRoot
    $lnk.Description = $a.Desc
    if (Test-Path $dockerIco) { $lnk.IconLocation = "$dockerIco,0" }
    $lnk.Save()
    Write-Host "Creado: $($a.Nombre).lnk"
}
