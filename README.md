# Sistema Planta San Miguel

Aplicación Django de gestión comercial, logística, producción y monitoreo de una planta purificadora. Los trabajadores acceden desde el navegador. PostgreSQL conserva los datos. Un proceso Django independiente recibe la telemetría de Mosquitto. Las aplicaciones de negocio comparten autenticación y auditoría.

## Instalación y verificación en el notebook

En PowerShell, desde la carpeta del proyecto, con Python 3.13, PostgreSQL 18 y Mosquitto para Windows instalados:

```powershell
Set-Location C:\SanMiguel\Proyecto
.\scripts\operar.ps1 instalar
.\scripts\operar.ps1 verificar
```

En una instalación nueva, copie `.env.example` a `.env` únicamente si falta el archivo privado. Complete los valores según [instalación](docs/INSTALACION_PLANTA.md). Para comprobar la aplicación sin usar la base configurada, ejecute:

```powershell
.\.venv_proyecto\Scripts\python.exe -B scripts\pruebas.py
```

Los comandos y los criterios para habilitar los servicios se encuentran en [operación](docs/OPERACION_MANTENIMIENTO.md). Consulte el [estado del proyecto](ESTADO_PROYECTO.md), [matriz de compatibilidad](docs/MATRIZ_COMPATIBILIDAD.md), [plan de pruebas](docs/PLAN_PRUEBAS.md), [seguridad](docs/SEGURIDAD.md), [alternativas de despliegue](docs/DESPLIEGUE_NUBE.md) y [manual para los trabajadores](docs/MANUAL_USUARIO.md).


## Demostración local con datos sintéticos

Después de la suite integrada, ejecute desde la raíz:

```powershell
.\.venv_proyecto\Scripts\python.exe -B scripts\demo.py iniciar
```

Deje esa consola abierta y abra `http://127.0.0.1:8000/cuentas/login/` en el notebook. El usuario de gerencia y su contraseña aleatoria se guardan en `acceso_demo.txt` dentro de la carpeta privada de QA más reciente que contenga `qa.dump`. Este acceso solo sirve para la demostración. Para detener la web y su instancia de PostgreSQL, pulse Ctrl+C en la misma consola o ejecute `.\.venv_proyecto\Scripts\python.exe -B scripts\demo.py detener` desde otra. Para repetir únicamente la verificación de ingreso, ejecute `.\.venv_proyecto\Scripts\python.exe -B scripts\demo.py comprobar` con la demo detenida.
