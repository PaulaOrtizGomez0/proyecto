# Dónde mantener el sistema

Condiciones consultadas el 28 de noviembre de 2026. Presupuesto adicional autorizado de $0 CLP.

| Alternativa | Continuidad y recursos | Decisión |
|---|---|---|
| Notebook actual | Permite validar el software con rapidez. Si sale de la planta deja de atender a los clientes. | Pruebas temporales. |
| Intel i5, 8 GB | Mantiene datos, broker y aplicación en la planta aun sin internet. Depende de energía, disco, red y personal local para recuperación. | Primera opción para el piloto permanente. Medir con dos puestos y la carga de trabajo real del i5. |
| Web y PostgreSQL gratuitos en internet | El acceso depende de internet. Un proceso MQTT persistente, los medios y las copias necesitan alojamiento adicional. | Evaluación o demostración con datos sintéticos. |
| Híbrida | Mantiene el control físico local. La sincronización exige persistencia, reintentos, identificación de eventos y reconciliación. | Posponer hasta que exista una necesidad que justifique ese mantenimiento. |

- Render desaconseja los servicios gratuitos para producción. El servicio web puede suspenderse y su disco local es efímero. Esto afecta archivos subidos y procesos de fondo. [Documentación del plan gratuito](https://render.com/docs/free)
- Neon anuncia 100 horas de cómputo y 1 GB por proyecto en su plan gratuito sin tarjeta. Cubrir PostgreSQL deja pendiente el proceso web y el receptor. [Precios de Neon](https://neon.com/pricing)
- Supabase anuncia 500 MB de base, 1 GB de archivos y pausa tras una semana sin actividad en el plan gratuito. [Precios de Supabase](https://supabase.com/pricing)
- OCI distingue recursos Always Free de un crédito de 30 días. La disponibilidad de capacidad y las condiciones de alta deben verificarse antes de elegir una región. [Preguntas frecuentes de OCI](https://www.oracle.com/cloud/free/faq/)
- HiveMQ anuncia una licencia Lab autogestionada de renovación manual y una prueba temporal para el servicio Starter administrado. El Mosquitto existente cubre el broker local. [Planes de HiveMQ](https://www.hivemq.com/pricing/)

La opción local evita suscripciones adicionales. Electricidad, conectividad, respaldo externo y reemplazo de hardware requieren evaluación de la empresa. No se contrató ningún servicio.

