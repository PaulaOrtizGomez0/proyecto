# Operación y recuperación

Ejecute los comandos desde `C:\SanMiguel\Proyecto` en el servidor. Cada proceso de aplicación debe tener una única instancia. En el notebook, para detener un proceso iniciado en primer plano pulse **Ctrl+C** en su propia consola. Los servicios Windows PostgreSQL y Mosquitto continúan independientes.

| Tarea | PowerShell |
|---|---|
| Comprobar servicios | `Get-Service postgresql-x64-18,mosquitto` |
| Verificar Django, conexión y migraciones | `.\scripts\operar.ps1 verificar` |
| Comprobar el software con datos sintéticos | `.\.venv_proyecto\Scripts\python.exe -B scripts\pruebas.py` |
| Iniciar web de desarrollo en el notebook | `.\scripts\operar.ps1 web-local` |
| Iniciar receptor real cuando la base y los sensores estén autorizados | `.\scripts\operar.ps1 mqtt` |
| Generar y leer de extremo a extremo un dump en formato custom | `.\scripts\operar.ps1 respaldo` |
| Instalar la versión fijada en el checkout actual | `.\scripts\operar.ps1 instalar` |
| Consultar espacio del disco | `Get-PSDrive -Name C` |
| Consultar memoria de procesos | `Get-Process python,postgres,mosquitto -ErrorAction SilentlyContinue \| Select-Object ProcessName,WorkingSet64` |
| Consultar última copia terminada | `Get-ChildItem respaldos -Recurse -Filter *.dump \| Sort-Object LastWriteTime -Descending \| Select-Object -First 1 Name,Length,LastWriteTime` |

Los parámetros de producción de Waitress se indican en [instalación](INSTALACION_PLANTA.md). Mantenga el broker disponible antes de iniciar el receptor. El panel de sensores y la hora de la última lectura permiten comprobar si las mediciones avanzan. La disponibilidad del servicio de Windows, por sí sola, no demuestra que ingresen mensajes.

## Respaldo, restauración y cambio de versión

1. Antes de cada actualización programe una ventana, registre la revisión Git y conserve requirements, configuración privada, medios y configuración/ACL de Mosquitto en un respaldo protegido. El dump cubre datos y esquema de la base, pero requiere aparte los roles globales y archivos.
2. Ejecute el respaldo. El script usa una carpeta privada por ejecución bajo `respaldos`, deja la extensión `.partial` si falla y solo asigna `.dump` tras leer el archivo con pg_restore. Registre fecha, tamaño y hash con `Get-FileHash -Algorithm SHA256 -LiteralPath $archivo` una vez asignada a `$archivo` la ruta del dump elegido. Mantenga una segunda copia cifrada en un soporte autorizado fuera del servidor y verifique su hash.
3. Ensaye la restauración en un clúster aislado, en una base vacía de nombre único. Confirme host, puerto, nombre y directorio de datos antes de escribir. `scripts/piloto_aislado.py` contiene la secuencia ejecutada con pg_dump, createdb y pg_restore, transacción única y comprobación de un registro. Los dumps de negocio requieren verificación separada de tablas, recuentos, restricciones, migraciones y archivos relacionados.
4. Para actualizar, descargue en una copia de trabajo separada la etiqueta o revisión autorizada, instale sus requirements y ejecute la suite aislada. Compruebe `manage.py migrate --plan` sobre la copia restaurada. Presente el plan y solicite autorización antes de intervenir la base real.
5. Tras aprobar la ventana, suspenda entradas nuevas, tome el respaldo final, actualice código y dependencias y ejecute exclusivamente las migraciones autorizadas. Valide inicio de sesión por rol, una lectura IoT, inventario, medios y reportes. Habilite el servicio cuando coincidan registros y permisos.
6. Si falla el despliegue, mantenga las escrituras suspendidas. Conserve el estado fallido para diagnóstico. Recupere el código y el entorno previos junto a una base aparte restaurada del respaldo compatible. Reconciliar los registros posteriores al respaldo requiere la participación de la empresa. Autorice explícitamente el cambio de destino antes de reabrir el acceso.

## Continuidad

Como propuesta inicial, una copia diaria permite aspirar a un RPO de 24 horas si se verifica que la copia concluyó y existe en otro soporte. Durante ventas intensivas la empresa debe decidir si puede perder un día de movimientos. RTO inicial para ensayar con el i5: cuatro horas incluyendo acceso al equipo, restauración, verificación y reapertura. Ambos objetivos requieren un simulacro cronometrado con volumen real.

| Incidente | Primera comprobación |
|---|---|
| Corte eléctrico o reinicio | Revisar energía, espacio y servicios. Verificar base y respaldo antes de iniciar un solo receptor y la web. |
| Caída de PostgreSQL | Suspender operaciones, comprobar servicio, disco y eventos. Evitar reintentos manuales de ventas hasta conocer su estado. |
| Web caída | Probar loopback, proceso WSGI y proxy. Si solo falla desde clientes, revisar el perfil de red y la IP. |
| MQTT o Wi-Fi caídos | Comprobar broker y hora de última lectura. Anotar intervalo perdido. Reconciliar contador con observación física antes de aceptar movimientos atrasados. |
| Sin internet | Comprobar la LAN. Bibliotecas visuales disponibles localmente. Las teselas del mapa dependen de su proveedor. |
| Disco insuficiente | Pausar cambios y revisar respaldos grandes. La limpieza requiere autorización y una copia externa comprobada. |
| Sensor defectuoso | Señalar la lectura como pendiente de verificación y aplicar los procedimientos locales de seguridad física. |

El inicio automático deberá configurarse y ensayarse en el i5 con una cuenta de servicio dedicada, orden de dependencias y reinicio limitado. La administración desde otra ciudad requiere un canal privado aprobado por la empresa y autenticación fuerte. Mantenga PostgreSQL y administración remota fuera de internet. Para logs de producción, establezca rotación y permisos en el servidor antes del piloto y excluya cuerpos de solicitudes de sensores, cookies y datos de clientes.

