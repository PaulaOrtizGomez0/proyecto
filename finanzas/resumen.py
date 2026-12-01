from datetime import date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum

from .models import GastoOperacional


CERO = Decimal("0")


def validar_periodo(desde, hasta, origen):

    if type(desde) is not date or type(hasta) is not date:
        raise ValidationError("Las fechas no son validas.")

    if desde > hasta:
        raise ValidationError(
            "La fecha inicial no puede superar la fecha final."
        )

    if origen not in ("REAL", "SIMULADO"):
        raise ValidationError("Origen financiero no valido.")


def obtener_resumen_gastos(desde, hasta, origen="REAL"):

    validar_periodo(desde, hasta, origen)

    base = GastoOperacional.objects.filter(
        activo=True,
        origen=origen,
        estado__in=["PENDIENTE", "PAGADO"]
    )

    devengados = base.filter(
        fecha_devengo__range=(desde, hasta)
    )

    resumen = devengados.aggregate(

        cantidad=Count("pk"),

        total_devengado=Sum("monto"),

        total_pendiente=Sum(
            "monto",
            filter=Q(estado="PENDIENTE")
        ),

        total_pagado_devengado=Sum(
            "monto",
            filter=Q(estado="PAGADO")
        ),

        cantidad_pendiente=Count(
            "pk",
            filter=Q(estado="PENDIENTE")
        ),

        cantidad_pagada=Count(
            "pk",
            filter=Q(estado="PAGADO")
        )
    )

    pagos = base.filter(
        estado="PAGADO",
        fecha_pago__range=(desde, hasta)
    ).aggregate(

        total=Sum("monto"),
        cantidad=Count("pk")
    )

    categorias = list(
        devengados.values(
            "categoria_id",
            "categoria__nombre"
        ).annotate(
            cantidad=Count("pk"),
            total=Sum("monto")
        ).order_by("-total", "categoria__nombre")
    )

    total_devengado = resumen["total_devengado"] or CERO

    for categoria in categorias:

        categoria["porcentaje"] = (
            round(
                categoria["total"] / total_devengado * 100,
                2
            )
            if total_devengado > 0
            else CERO
        )

    return {

        "desde": desde,
        "hasta": hasta,
        "origen": origen,

        "cantidad_gastos": resumen["cantidad"],

        "total_devengado": total_devengado,

        "total_pendiente": (
            resumen["total_pendiente"] or CERO
        ),

        "total_pagado_devengado": (
            resumen["total_pagado_devengado"] or CERO
        ),

        "total_pagado_periodo": pagos["total"] or CERO,

        "cantidad_pendiente": resumen["cantidad_pendiente"],

        "cantidad_pagada": resumen["cantidad_pagada"],

        "cantidad_pagos_periodo": pagos["cantidad"],

        "categorias": categorias,

        "hay_registros": resumen["cantidad"] > 0,

        "hay_pagos": pagos["cantidad"] > 0
    }

