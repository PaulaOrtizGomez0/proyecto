# Seguridad y acceso

La clave de Django y el token de sensores se cargan desde variables privadas. El ejemplo público contiene campos vacíos. Las copias previas, entornos, dumps, medios, archivos de revisión y configuración Wi-Fi permanecen locales. El firmware publicable obtiene sus tres parámetros desde `config_privada.h`; cree ese archivo localmente a partir del ejemplo. La compilación requiere contrastar el modelo de placa y las versiones reales de Arduino-ESP32, PubSubClient y NewPing.

El token anterior estaba duplicado en una cadena de documentación de la API. Durante el diagnóstico apareció esa línea en la salida de una herramienta. Debe tratarse como expuesto y rotarse con los clientes antes de producción. Coordine la rotación de la clave de sesiones por separado. Los originales privados permiten recuperación y requieren el mismo control de acceso que las credenciales vigentes.

## Actores y permisos del diseño objetivo

| Actor | Acceso previsto en UML-00 a UML-03 |
|---|---|
| Administrador | Sesión interna. Administra usuarios, permisos, configuraciones, clientes, productos e inventario. Consulta el monitoreo, las alertas y el historial. |
| Gerente | Sesión interna. Consulta usuarios y permisos, configuraciones, clientes, productos, inventario, reportes y monitoreo. Su acceso de gestión interna es de lectura. |
| Operario | Sesión interna. Consulta el panel operacional, las alertas y el historial de mediciones. Los permisos adicionales sobre gestión interna figuran pendientes en UML-01. |
| Cliente | Acceso público al catálogo. Prepara y revisa una solicitud. Puede abrir WhatsApp y enviarla manualmente. La preparación y apertura deben conservar pedidos y existencias. |

Django admite tres perfiles internos. Cliente accede al catálogo sin iniciar sesión. Las cuentas con roles históricos quedan fuera de la autenticación y sus registros se conservan. El panel de Conductor y las operaciones sobre rutas y entregas se retiraron también del administrador. Al desplegar este cambio, los usuarios internos deben iniciar sesión de nuevo por el cambio de backend. En el catálogo público, Django comprueba disponibilidad y muestra el resumen en la respuesta al formulario. La sesión conserva el carrito. La solicitud con datos de contacto se entrega al navegador con caché deshabilitada y el cliente decide si abre el enlace a WhatsApp.

Las pruebas existentes incluyen roles, dashboards, ventas, inventario y acceso a API. El alcance efectivo se valida por vista y objeto con cuentas de la empresa. La API de sensores utiliza una credencial compartida. El firmware histórico y el receptor mantienen MQTT sobre TCP. Para la red definitiva hacen falta cuentas y ACL por dispositivo o función, segmentación y transporte protegido compatibles con el firmware aprobado. Las credenciales opcionales del receptor por sí solas no cifran el tráfico.

Para PostgreSQL, use un propietario para migraciones y una cuenta diferente para ejecución sin privilegios de superusuario, creación de bases ni roles. Conceda acceso solo a la base, esquema, tablas y secuencias que utiliza Django. Ensaye los permisos en QA antes de cambiar usuarios o privilegios de la planta.

Al 28 de noviembre rige la Ley 19.628. La reforma de la Ley 21.719 entra en vigor el 1 de diciembre de 2026. La empresa debe identificar finalidad, acceso, conservación y eliminación para RUT, domicilios, ventas, despachos y registros de actividad, además de definir responsable para solicitudes e incidentes. Queda pendiente la validación jurídica y operativa. [Ley 19.628](https://www.bcn.cl/leychile/N?f=2023-05-09&i=141599) · [Ley 21.719](https://www.bcn.cl/leychile/navegar?f=2026-12-01&i=1209272)

