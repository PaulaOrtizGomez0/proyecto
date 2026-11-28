# Compatibilidad verificada el 28 de noviembre de 2026

| Componente | Histórico o instalado al inicio | Estable publicada consultada | Selección y verificación |
|---|---|---|---|
| Python | 3.13.13 | 3.15.2, parche 3.13.18 | 3.13.13 local para mantener el intérprete del notebook. Rama en mantenimiento de seguridad. Evaluar actualización de parche con autorización. |
| Django | 5.2.8 | 6.1.3 | 6.1.3. Suite aprobada en 5.2.19, 6.0.10 y 6.1.3. La serie 6.1 admite Python 3.13 y tiene soporte extendido previsto hasta diciembre de 2027. |
| DRF | 3.16.1 | 3.18.3 | 3.18.3. Suite de aplicación y API aprobada. |
| PostgreSQL | Binario 18.6 | 19.0, parche 18.7 | Motor local conservado. QA, migraciones y restauración verificados en 18.6. La versión efectiva del servidor operativo requiere autenticación. |
| Controlador | psycopg2-binary 2.9.11 | psycopg2-binary 2.9.13, psycopg 3.3.9 | Psycopg 3.3.9 y binario de la misma versión. Probados contra PostgreSQL real en Windows. |
| Paho MQTT | 2.1.0 | 2.2.0 | 2.2.0. API de callbacks v2 y lectura persistida. |
| Mosquitto | 2.1.2 | 2.1.4 | 2.1.2 local. Actualización del servicio sujeta a ventana autorizada. |
| Pillow | 12.0.0 | 13.0.0 | 13.0.0. Soporte para ImageField. |
| python-dotenv | 1.2.1 | 1.2.4 | 1.2.4. Carga de configuración en los procesos probados. |
| django-widget-tweaks | 1.5.0 | 1.6.0 | 1.6.0. Preservado para las plantillas. |
| asgiref / sqlparse / tzdata | 3.11.0 / 0.5.3 / 2025.2 | 3.13.0 / 0.6.1 / 2026.6 | Versiones resueltas y fijadas para Windows. |
| asyncio-mqtt | 0.16.2 | Sin consulta de versión final | Excluido del entorno nuevo. El receptor implementado usa Paho síncrono. |
| Waitress / WhiteNoise | Ausentes de la línea base | 3.0.2 / 6.12.0 | Servidor WSGI y estáticos, verificados por HTTP local. |
| Bootstrap / Icons | 5.3.3 / 1.11.3 | 5.3.9 / 1.13.2 | Conservadas las versiones visuales originales hasta validación de apariencia. Recursos copiados de paquetes verificados por integridad del registro, licencias incluidas. |
| Leaflet / Chart.js | 1.9.4 / URL sin versión | 1.9.4 / 4.6.2 | Versiones locales fijadas. Teselas y comportamiento visual en clientes pendientes. |
| Arduino-ESP32, PubSubClient y NewPing | Versiones del dispositivo sin registro comprobado | Pendientes | Preservado el protocolo. Firmware saneado separado de configuración privada. Compilación y validación física pendientes. |

Para los 13 paquetes de requirements, la API JSON de PyPI devolvió cero avisos no retirados en el campo de vulnerabilidades de esas versiones el día de consulta. Esta comprobación cubre lo registrado por PyPI; siguen pendientes auditoría del frontend, firmware y binarios del sistema. La suite prueba la compatibilidad del conjunto con los casos existentes.

Fuentes: [Django](https://www.djangoproject.com/download/), [notas 6.1](https://docs.djangoproject.com/en/6.1/releases/6.1/), [Python](https://www.python.org/downloads/), [PostgreSQL](https://www.postgresql.org/support/versioning/), [PyPI](https://pypi.org/), [Mosquitto](https://mosquitto.org/download/), [registro npm](https://registry.npmjs.org/).

