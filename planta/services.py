# planta/services.py
from django.utils import timezone
from planta.models import Estanque
from sensores.models import Sensor, Alerta, LecturaSensor


def obtener_resumen_planta():
    """
    Retorna datos agregados para el dashboard:
    - estanques
    - total sensores
    - lecturas de hoy
    - alertas activas
    """
    hoy = timezone.now().date()

    estanques = Estanque.objects.all()
    total_sensores = Sensor.objects.count()
    lecturas_hoy = LecturaSensor.objects.filter(fecha_hora__date=hoy).count()
    alertas_activas = Alerta.objects.filter(atendida=False).order_by("-created_at")[:10]

    return {
        "estanques": estanques,
        "total_sensores": total_sensores,
        "lecturas_hoy": lecturas_hoy,
        "alertas_activas": alertas_activas,
    }


def obtener_stock_comercial_bidones():
    """Existencias oficiales de productos físicos activos en bodega central."""
    from django.core.exceptions import ValidationError
    from django.db.models import Sum
    from inventario.models import StockProducto
    from inventario.services import obtener_bodega_central

    try:
        bodega = obtener_bodega_central()
    except ValidationError as error:
        return {"stock_10": None, "stock_20": None,
                "error": "; ".join(error.messages)}

    filas = StockProducto.objects.filter(
        ubicacion=bodega, activo=True, producto__activo=True,
        producto__componentes__isnull=True,
        producto__presentacion_litros__in=[10, 20],
    ).values("producto__presentacion_litros").annotate(total=Sum("cantidad"))
    totales = {int(f["producto__presentacion_litros"]): f["total"] for f in filas}
    return {"stock_10": totales.get(10, 0), "stock_20": totales.get(20, 0), "error": ""}
