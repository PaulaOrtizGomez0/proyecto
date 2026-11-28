# Seguridad y acceso

La clave de Django y el token de sensores se cargan desde variables privadas. El ejemplo público contiene campos vacíos. Las copias previas, entornos, dumps, medios, archivos de revisión y configuración Wi-Fi permanecen locales. El firmware publicable obtiene sus tres parámetros desde `config_privada.h`; cree ese archivo localmente a partir del ejemplo. La compilación requiere contrastar el modelo de placa y las versiones reales de Arduino-ESP32, PubSubClient y NewPing.

El token anterior estaba duplicado en una cadena de documentación de la API. Durante el diagnóstico apareció esa línea en la salida de una herramienta. Debe tratarse como expuesto y rotarse con los clientes antes de producción. Coordine la rotación de la clave de sesiones por separado. Los originales privados permiten recuperación y requieren el mismo control de acceso que las credenciales vigentes.

| Rol del modelo de usuario | Comprobación en el piloto |
|---|---|
| Administrador | Crear una cuenta de prueba y revisar límites de administración, exportaciones y auditoría. |
| Gerente | Abrir los reportes habilitados y comprobar el alcance de los datos comerciales visibles. |
| Operario | Registrar una operación autorizada en QA y comprobar denegación de funciones de administración. |
| Conductor | Verificar que un segundo conductor no pueda consultar ni modificar una asignación ajena. |

Las pruebas existentes incluyen roles, dashboards, ventas, inventario y acceso a API. El alcance efectivo se valida por vista y objeto con cuentas de la empresa. La API de sensores utiliza una credencial compartida. El firmware histórico y el receptor mantienen MQTT sobre TCP. Para la red definitiva hacen falta cuentas y ACL por dispositivo o función, segmentación y transporte protegido compatibles con el firmware aprobado. Las credenciales opcionales del receptor por sí solas no cifran el tráfico.

Para PostgreSQL, use un propietario para migraciones y una cuenta diferente para ejecución sin privilegios de superusuario, creación de bases ni roles. Conceda acceso solo a la base, esquema, tablas y secuencias que utiliza Django. Ensaye los permisos en QA antes de cambiar usuarios o privilegios de la planta.

Al 28 de noviembre rige la Ley 19.628. La reforma de la Ley 21.719 entra en vigor el 1 de diciembre de 2026. La empresa debe identificar finalidad, acceso, conservación y eliminación para RUT, domicilios, ventas, despachos y registros de actividad, además de definir responsable para solicitudes e incidentes. Queda pendiente la validación jurídica y operativa. [Ley 19.628](https://www.bcn.cl/leychile/N?f=2023-05-09&i=141599) · [Ley 21.719](https://www.bcn.cl/leychile/navegar?f=2026-12-01&i=1209272)

