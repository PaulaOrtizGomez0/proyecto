from calendar import monthrange
from datetime import date

from django.db.models import Max, Q
from django.utils import timezone

from .models import ComponenteFiltracion


def sumar_meses(fecha, meses):
    indice = fecha.year * 12 + fecha.month - 1 + meses
    anio, mes = divmod(indice, 12)
    mes += 1

    dia = min(fecha.day, monthrange(anio, mes)[1])

    return date(anio, mes, dia)


def calcular_estado(componente, ultima_mantencion, hoy=None):

    hoy = hoy or timezone.localdate()

    resultado = {
        "componente": componente,
        "ultima_mantencion": ultima_mantencion,
        "proxima_mantencion": None,
        "dias_restantes": None,
        "dias_atraso": 0,
        "estado": "SIN_HISTORIAL",
        "color": "secondary",
        "mensaje": "Sin historial de mantencion",
    }

    if ultima_mantencion is None:
        return resultado

    proxima = sumar_meses(
        ultima_mantencion,
        componente.frecuencia_meses
    )

    dias = (proxima - hoy).days

    resultado.update({
        "proxima_mantencion": proxima,
        "dias_restantes": dias,
        "dias_atraso": max(0, -dias),
    })

    if dias < 0:
        estado = "VENCIDA"
        color = "danger"
        mensaje = f"Mantencion vencida hace {abs(dias)} dias"

    elif dias == 0:
        estado = "VENCE_HOY"
        color = "danger"
        mensaje = "Mantencion requerida hoy"

    elif dias <= 7:
        estado = "PRIORITARIA"
        color = "warning"
        mensaje = f"Faltan {dias} dias"

    elif dias <= 15:
        estado = "PROXIMA"
        color = "warning"
        mensaje = f"Faltan {dias} dias"

    else:
        estado = "AL_DIA"
        color = "success"
        mensaje = f"Faltan {dias} dias"

    resultado.update({
        "estado": estado,
        "color": color,
        "mensaje": mensaje,
    })

    return resultado


def obtener_estados_mantenimiento(origen="REAL", hoy=None):

    hoy = hoy or timezone.localdate()

    if origen not in ("REAL", "SIMULADO"):
        raise ValueError("Origen de mantenimiento invalido")

    componentes = (
        ComponenteFiltracion.objects
        .filter(activo=True, etapa__activo=True)
        .select_related("etapa")
        .annotate(
            ultima_fecha=Max(
                "historial__mantenimiento__fecha",
                filter=Q(
                    historial__activo=True,
                    historial__reinicia_ciclo=True,
                    historial__mantenimiento__activo=True,
                    historial__mantenimiento__origen=origen,
                    historial__mantenimiento__fecha__lte=hoy,
                )
            )
        )
        .order_by("etapa__orden", "codigo")
    )

    return [
        calcular_estado(
            componente,
            componente.ultima_fecha,
            hoy=hoy
        )
        for componente in componentes
    ]


def resumen_mantenimiento(origen="REAL", hoy=None):

    estados = obtener_estados_mantenimiento(
        origen=origen,
        hoy=hoy
    )

    return {
        "total": len(estados),
        "al_dia": sum(
            e["estado"] == "AL_DIA" for e in estados
        ),
        "proximas": sum(
            e["estado"] in ("PROXIMA", "PRIORITARIA")
            for e in estados
        ),
        "vence_hoy": sum(
            e["estado"] == "VENCE_HOY" for e in estados
        ),
        "vencidas": sum(
            e["estado"] == "VENCIDA" for e in estados
        ),
        "sin_historial": sum(
            e["estado"] == "SIN_HISTORIAL" for e in estados
        ),
        "componentes": estados,
    }

