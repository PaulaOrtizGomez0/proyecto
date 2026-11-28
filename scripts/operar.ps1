param(
    [Parameter(Mandatory)]
    [ValidateSet('verificar','instalar','web-local','mqtt','respaldo')]
    [string]$Accion
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path $PSScriptRoot)
try {
    $py = '.\.venv_proyecto\Scripts\python.exe'
    if ($Accion -eq 'instalar') {
        if (!(Test-Path $py)) {
            python -m venv .venv_proyecto
            if ($LASTEXITCODE) { throw 'Falló la creación del entorno' }
        }
        & $py -m pip install -r requirements.txt
        if ($LASTEXITCODE) { throw 'Falló la instalación' }
        & $py -m pip check
    } elseif ($Accion -eq 'verificar') {
        & $py -B manage.py check
        if ($LASTEXITCODE) { throw 'Falló la comprobación Django' }
        & $py -B scripts/db_operacion.py verificar
    } elseif ($Accion -eq 'respaldo') {
        & $py -B scripts/db_operacion.py respaldo
    } elseif ($Accion -eq 'mqtt') {
        & $py -B manage.py mqtt_listener
    } else {
        & $py -B manage.py runserver 127.0.0.1:8000 --noreload
    }
    if ($LASTEXITCODE) { throw "Falló la operación $Accion" }
} finally { Pop-Location }

