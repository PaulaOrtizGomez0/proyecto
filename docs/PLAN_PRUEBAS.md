# Plan y evidencias del 28 de noviembre de 2026

La suite reutiliza las aplicaciones y migraciones reales, con PostgreSQL independiente limitado a loopback y credenciales aleatorias. El programa verifica `SHOW data_directory` antes de trabajar. Cada ejecución conserva sus archivos privados de QA dentro del proyecto y detiene su clúster al salir.

| Comprobación | Resultado observado |
|---|---|
| Django 5.2.8 y controlador histórico | 131 pruebas aprobadas en 43,713 s. |
| Django 5.2.19 y Psycopg 3 | 131 aprobadas en 45,362 s. |
| Django 6.0.10 y Psycopg 3 | 131 aprobadas en 51,595 s. |
| Django 6.1.3 y Psycopg 3 en entorno de actualización | 131 aprobadas en 92,449 s. |
| Entorno final reinstalado y suite integrada | 131 aprobadas en 124,605 s. Incluye pruebas existentes de roles, dashboards y dos compras simultáneas. Las duraciones reflejan ejecuciones distintas, sin benchmark controlado. |
| Contrato MQTT básico | Broker y receptor independientes del servicio de planta. Lectura de 45 % procesada en un estanque ficticio de 100 litros y persistida como 45 litros. |
| HTTP real | Waitress entregó el formulario de ingreso con CSRF por loopback. Pruebas de roles comprueban la redirección de inicio de sesión. |
| Perfil de producción | Con secretos sintéticos y proxy loopback, HTTP devolvió 301 hacia HTTPS. Una solicitud con esquema reenviado por el proxy recibió HTTP 200 y 232.803 bytes del CSS local. TLS y confianza del certificado pendientes en planta. |
| Checks | pip check sin conflictos. Django system check sin incidencias. En QA, makemigrations --check --dry-run sin diferencias. check --deploy con el perfil de producción emite W005 y W021 por HSTS para subdominios y precarga. La decisión sobre esos parámetros depende del dominio definitivo. |
| Respaldo y recuperación QA | Se creó un dump, se restauró en otra base y se recuperó la lectura de 45 litros. Los dos dumps históricos se pudieron leer completos y listar con pg_restore 18.6. |
| Base operativa | Falló autenticación en el servidor local. Estructura real, migraciones pendientes, integridad y recuperación de estos datos siguen pendientes. |
| Físicas | Ambos computadores cliente, latencia real, pH calibrado, conteo IR, reinicio del ESP32, reconexión, ACL y TLS del broker pendientes en planta. |

Para repetir: `.\.venv_proyecto\Scripts\python.exe -B scripts\pruebas.py`. El ensayo requiere los binarios PostgreSQL 18 y Mosquitto en sus directorios de instalación de Windows. Los mensajes de desconexión de Paho durante el cierre de un cliente de QA no sustituyen la comprobación de persistencia SQL.

Antes del piloto, pruebe con cuentas separadas acceso directo a URLs según el rol y rechazo de las antiguas rutas de logística, stock bajo dos operaciones concurrentes, retención y orden de eventos IR, recuperación tras caída de red y corte eléctrico. Para medir rendimiento, registre datos de prueba, versión, ruta, navegador, RAM, estado de caché y al menos 30 muestras por operación en cada cliente. Use como metas preliminares 500 ms de respuesta del servidor, 3 s para una pantalla y 2 s para telemetría. Aún no hay mediciones que acrediten esas metas.


**Ensayo de demostración.** El comando `scripts/demo.py comprobar` abrió Waitress en 127.0.0.1:8000, inició sesión mediante un POST con CSRF y cookies, siguió la redirección al panel de gerencia y recuperó el CSS local. Cerró la web y el PostgreSQL de demostración al terminar.

Tras retirar Conductor y logística se sustituyeron las pruebas de operación de rutas por verificaciones de su retirada y de la denegación de acceso a cuentas históricas. Suite actual: 124 pruebas aprobadas en 73,622 s sobre PostgreSQL aislado. Pasaron también las comprobaciones integradas de MQTT, HTTP y recuperación de respaldo.

**Catálogo UML-03.** En una sesión anónima, cargar cinco unidades en el carrito y revisar la solicitud. Verificar el importe del resumen y del mensaje, la presencia del enlace de apertura manual, la conservación del carrito y la ausencia de altas en clientes, pedidos, detalles y movimientos de stock. Repetir la solicitud y comprobar que los conteos se mantienen. Con existencias insuficientes, comprobar que se informa la disponibilidad y que el carrito se conserva. El envío manual desde WhatsApp queda fuera de la prueba automatizada.
