param(
    [Parameter(Mandatory)]
    [ValidateSet('verificar','instalar','web-local','web-produccion','estado','preparar-inicio','mqtt','respaldo')]
    [string]$Accion,
    [string]$CuentaServicio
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
    } elseif ($Accion -eq 'preparar-inicio') {
        if (!$CuentaServicio) { throw 'Indique -CuentaServicio con la cuenta local destinada al servicio.' }
        $destino = New-Item -ItemType Directory -Path ("_privado_inicio_" + [guid]::NewGuid().ToString('N') + ".bak")
        $principal = New-ScheduledTaskPrincipal -UserId $CuentaServicio -LogonType S4U -RunLevel Limited
        $ajustes = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
        foreach ($modo in @('web-produccion','mqtt','respaldo')) {
            $accionTarea = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory (Get-Location).Path -Argument ('-NoProfile -NonInteractive -File "' + $PSCommandPath + '" ' + $modo)
            $inicio = if ($modo -eq 'respaldo') { New-ScheduledTaskTrigger -Daily -At '22:00' } else { New-ScheduledTaskTrigger -AtStartup }
            $tarea = New-ScheduledTask -Action $accionTarea -Trigger $inicio -Settings $ajustes -Principal $principal
            Export-ScheduledTask -InputObject $tarea | Out-File -LiteralPath (Join-Path $destino.FullName ($modo + '.xml')) -Encoding Unicode
        }
        Write-Output ("Definiciones preparadas en " + $destino.Name)
        return
    } elseif ($Accion -eq 'estado') {
        Get-Service postgresql-x64-18,mosquitto | Select-Object Name,Status
        Get-PSDrive -Name C | Select-Object Name,Free
        & $py -B scripts/db_operacion.py verificar
    } elseif ($Accion -eq 'web-produccion') {
        $previousSettings = $env:DJANGO_SETTINGS_MODULE
        try {
            $env:DJANGO_SETTINGS_MODULE = 'App_psm.settings_produccion'
            & $py -B manage.py check --deploy
            if ($LASTEXITCODE) { throw 'Configuración de producción inválida' }
            & '.\.venv_proyecto\Scripts\waitress-serve.exe' --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto App_psm.wsgi:application
        } finally { $env:DJANGO_SETTINGS_MODULE = $previousSettings }
    } elseif ($Accion -eq 'mqtt') {
        & $py -B manage.py mqtt_listener
    } else {
        & $py -B manage.py runserver 127.0.0.1:8000 --noreload
    }
    if ($LASTEXITCODE) { throw "Falló la operación $Accion" }
} finally { Pop-Location }

