from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.utils import timezone

from notificaciones.models import Notificacion
from .services import obtener_estados_mantenimiento


@transaction.atomic
def generar_alertas_mantenimiento():

    hoy = timezone.localdate()

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            [31012026]
        )

    Usuario = get_user_model()

    usuarios = list(
        Usuario.objects.filter(
            is_active=True,
            rol__in=["ADMIN", "GERENTE"]
        )
    )

    estados = obtener_estados_mantenimiento(
        origen="REAL",
        hoy=hoy
    )

    niveles = {
        "PROXIMA": "Proxima mantencion",
        "PRIORITARIA": "Mantencion prioritaria",
        "VENCE_HOY": "Mantencion requerida hoy",
        "VENCIDA": "Mantencion vencida",
    }

    creadas = 0
    existentes = 0
    reactivadas = 0
    vigentes = []

    for item in estados:

        estado = item["estado"]

        if estado not in niveles:
            continue

        componente = item["componente"]
        proxima = item["proxima_mantencion"]

        titulo = (
            f"[MANT-AUTO] {componente.codigo} - "
            f"{proxima.isoformat()} - {estado}"
        )

        mensaje = (
            f"{niveles[estado]}: {componente.nombre}. "
            f"Fecha programada: {proxima:%d/%m/%Y}. "
            f"Estado al {hoy:%d/%m/%Y}: "
            f"{item['mensaje']}."
        )

        for usuario in usuarios:

            alerta, creada = Notificacion.objects.get_or_create(
                usuario=usuario,
                tipo="MANTENCION",
                titulo=titulo,
                defaults={
                    "mensaje": mensaje,
                    "leida": False,
                    "activo": True
                }
            )

            if creada:
                creadas += 1

            else:
                existentes += 1

                if not alerta.activo:
                    alerta.activo = True
                    alerta.leida = False
                    alerta.fecha_leida = None
                    reactivadas += 1

                alerta.mensaje = mensaje

                alerta.save(update_fields=[
                    "activo",
                    "leida",
                    "fecha_leida",
                    "mensaje",
                    "updated_at"
                ])

            vigentes.append(alerta.pk)

    desactivadas = (
        Notificacion.objects.filter(
            tipo="MANTENCION",
            titulo__startswith="[MANT-AUTO]",
            activo=True
        )
        .exclude(pk__in=vigentes)
        .update(
            activo=False,
            updated_at=timezone.now()
        )
    )

    return {
        "fecha": hoy,
        "destinatarios": len(usuarios),
        "componentes": len(estados),
        "alertas_creadas": creadas,
        "alertas_existentes": existentes,
        "alertas_reactivadas": reactivadas,
        "alertas_desactivadas": desactivadas,
    }

