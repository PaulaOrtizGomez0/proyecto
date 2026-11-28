# Instalación en planta

## Notebook de pruebas

1. Abra PowerShell en `C:\SanMiguel\Proyecto`. Ejecute `.\scripts\operar.ps1 instalar`. En esta copia el entorno ya está instalado. Los directorios históricos `venv` y `.venv` se conservan.
2. Edite el archivo privado `.env`. Use la base, el usuario y la contraseña vigentes para `DB_NAME`, `DB_USER` y `DB_PASSWORD`. El PostgreSQL local usa `DB_HOST=127.0.0.1` y normalmente `DB_PORT=5432`. Las variables del proceso tienen precedencia sobre el archivo. Si el valor incluye espacios o un comentario, use el formato entre comillas de python-dotenv.
3. Configure `DJANGO_SECRET_KEY`, `SENSORES_API_TOKEN`, `DJANGO_DEBUG` y `DJANGO_ALLOWED_HOSTS`. En el servidor permanente use credenciales independientes. La copia de trabajo ya tiene sus claves privadas. Evite sobrescribirlas con el ejemplo.
4. Ejecute `.\scripts\operar.ps1 verificar`. Se espera la versión del servidor y cero migraciones pendientes. Si falla la autenticación, valide el usuario y la base en pgAdmin mediante una conexión nueva. Si aparecen migraciones pendientes, siga el procedimiento de actualización y obtenga autorización antes de aplicarlas.
5. Ejecute `.\scripts\operar.ps1 web-local` y abra `http://127.0.0.1:8000/cuentas/login/`. Este comando usa el servidor de desarrollo.
6. La prueba reproducible de MQTT está incluida en `scripts\pruebas.py`. El receptor real utiliza `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC` y, si se configuraron, `MQTT_USERNAME` y `MQTT_PASSWORD`. Compruebe en la base de destino que existen los estanques con los nombres utilizados por el receptor antes de iniciarlo.

## Prueba desde los computadores de planta

Conecte ambos equipos y el notebook a la misma red privada. Use una base y cuentas exclusivas de prueba si transporta las sesiones por HTTP. En el notebook ejecute `Get-NetIPConfiguration` y confirme la IPv4 del adaptador físico con puerta de enlace. La dirección observada durante el trabajo se registra en el informe de la sesión y puede cambiar en la planta.

Agregue la IPv4 confirmada a `DJANGO_ALLOWED_HOSTS`, separada por coma. Para una demostración HTTP con el servidor de desarrollo, habilite `DJANGO_DEBUG=True` únicamente en el entorno de prueba aislado para servir los estáticos. Arranque en la dirección real, desde la raíz:

```powershell
$ipPlanta = Read-Host 'IPv4 del notebook en la red privada de prueba'
.\.venv_proyecto\Scripts\python.exe manage.py runserver "${ipPlanta}:8000" --noreload
```

En los dos clientes abra Edge o Chrome y escriba `http://<IPv4-del-notebook>:8000/cuentas/login/`. Sustituya el texto entre ángulos por esa IPv4. Inicie sesión con una cuenta de prueba, abra el panel de su rol y cierre sesión. En el escritorio use **Nuevo → Acceso directo**, pegue la dirección comprobada y escriba **Planta San Miguel**. Los clientes solo necesitan el navegador.

Si falla, en el cliente ejecute `Test-NetConnection <IPv4-del-notebook> -Port 8000` con la dirección real. Si el puerto responde y Django devuelve 400, compruebe los hosts permitidos. Si no responde, revise Wi-Fi, aislamiento entre clientes, perfil privado y enlace del servidor. Una excepción de firewall requiere autorización y alcance limitado a la subred privada.

## Servidor permanente

Instale el servicio en el i5 después de validar capacidad, disco y disponibilidad con la empresa. Mantenga PostgreSQL local, cuenta de servicio de privilegio mínimo y archivos multimedia privados con acceso controlado. Para producción prepare un certificado confiable en ambos clientes y un proxy HTTPS administrado en el i5. Haga que el proxy sobrescriba los encabezados reenviados y que Waitress solo escuche en loopback. Use credenciales de producción y defina los hosts y orígenes HTTPS reales.

```powershell
$env:DJANGO_SETTINGS_MODULE='App_psm.settings_produccion'
.\.venv_proyecto\Scripts\python.exe manage.py check --deploy
.\.venv_proyecto\Scripts\python.exe manage.py collectstatic --noinput
.\.venv_proyecto\Scripts\waitress-serve.exe --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto App_psm.wsgi:application
```

Use una consola propia del servicio para estas variables. WhiteNoise sirve los estáticos recolectados. Antes de usar medios privados en producción, implemente la autorización de descarga que corresponda a cada recurso. La instalación del proxy, la confianza del certificado, el inicio automático y el acceso desde otras máquinas siguen sujetos al piloto físico.

