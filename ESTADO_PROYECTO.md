# Estado al 28 de noviembre de 2026

**Demostración validada con datos sintéticos en el notebook. Piloto empresarial y producción pendientes.** Django 6.1.3, Python 3.13.13 y PostgreSQL aislado 18.6. Se comprobaron inicio de sesión por rol en la suite, formularios y dashboards, recepción MQTT, recuperación de respaldo y servidor WSGI. Costos adicionales incurridos: $0 CLP.

## Prioridades y avance

El porcentaje es la fracción de hitos enumerados con evidencia completa. Cada hito tiene igual peso dentro de su prioridad. Mide estos hitos verificables y no estima horas ni garantiza preparación operativa.

| Prioridad | Hitos completos | Hitos abiertos | Avance |
|---|---|---|---|
| P0 | Inventario inicial, dependencias fijadas, entorno limpio, checks Django, web local QA, conservación y lectura de dumps existentes | Acceso a base operativa, cierre de exposición del token, acceso desde ambos clientes | 6/9 = 67 % |
| P1 | Modernización incremental, WSGI local, lectura MQTT simulada, recuperación QA, concurrencia de checkout comprobada por la suite | HTTPS físico, seguridad del broker en planta, recuperación de datos comerciales, arranque automático probado, aceptación física | 5/10 = 50 % |
| P2 | Comparación documentada de alternativas de infraestructura | Rendimiento medido en ambos clientes, monitoreo continuo, acceso remoto aprobado, integración continua | 1/5 = 20 % |

## Evidencia y pendientes

- Git usa la rama `main`. Las exclusiones separan secretos, dumps, QA, medios y versiones anteriores. La publicación remota requiere confirmar la cuenta personal, nombre **Proyecto**, visibilidad **privada**, contenido preparado y autorización de push.
- La copia previa de archivos modificados está en una carpeta privada local con prefijo `_privado_`. La carpeta de QA conserva la prueba de recuperación sintética. El respaldo generado con el script operativo durante su validación contiene únicamente datos QA.
- La base operativa rechazó autenticación local en el puerto 5432. El valor configurado contenía texto característico de plantilla. Confirmar los campos privados con una conexión nueva en pgAdmin, volver a ejecutar `.\scripts\operar.ps1 verificar` y comprobar inventario de tablas, historial de migraciones y privilegios en solo lectura. Ninguna migración aplicada sobre la base empresarial.
- La referencia anterior del contador IR se actualiza si llega un valor menor. Un evento antiguo puede confundirse con un reinicio y alterar el siguiente delta. Validar una secuencia real con identificador de arranque u orden de eventos antes de aprobar el conteo para inventario. No se cambió la regla comercial.
- Para MQTT físico faltan autorización del dispositivo, autenticación del broker, calibración, cortes de Wi-Fi, mensajes retenidos, rebotes y comportamiento al reiniciar. El ensayo local usa un tópico distinto y sin actuadores.
- Los dos dumps históricos son legibles. La prueba de restauración completada usa datos sintéticos. El ensayo de recuperación de un dump comercial requiere destino privado acordado con la empresa.
- Seguridad restante incluye rotar el token que apareció en una salida de diagnóstico, habilitar TLS en el servidor permanente, revisar autorización de medios privados y definir privilegios PostgreSQL con la empresa. Los comandos de operación y rollback están en el manual de mantenimiento.
- Tras corregir la conexión, verificar permisos e integridad y generar un respaldo. Después, realizar el piloto desde el i5 y el Celeron con cuentas de prueba. Levantar un acta de resultados con la empresa antes de habilitar producción.

Los cambios por componente están en [CHANGELOG](CHANGELOG.md). Para repetir o interpretar las pruebas, consulte [plan y resultados](docs/PLAN_PRUEBAS.md).


**Control Git y demostración.** Primer commit local `997d058`, 353 archivos. El análisis de rutas, formatos de clave y coincidencias con secretos conocidos pasó en los candidatos y en los blobs del índice. Se añadió después una demo reproducible de gerencia con la base sintética restaurada. La URL, el inicio y la detención están en el README.
