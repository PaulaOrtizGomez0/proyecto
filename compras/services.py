
from decimal import Decimal
import uuid

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from inventario.models import (
    Ubicacion,
    StockInsumo,
    MovimientoInventario,
)

from inventario.services import obtener_bodega_central

from .models import OrdenCompra


def generar_numero_orden():

    fecha = timezone.localdate().strftime("%Y%m%d")

    identificador = uuid.uuid4().hex[:8].upper()

    return f"OC-{fecha}-{identificador}"


@transaction.atomic
def recepcionar_orden(orden_id, usuario=None):
    """
    Recepciona una orden de compra de manera atómica.

    1. Bloquea la orden.
    2. Verifica su estado.
    3. Comprueba que corresponde a la bodega central.
    4. Bloquea la bodega para evitar condiciones de carrera.
    5. Actualiza el stock de los insumos.
    6. Registra los movimientos con usuario y detalle de compra.
    7. Marca la orden como recepcionada.

    Si ocurre un error, toda la transacción se revierte.
    """

    orden = (
        OrdenCompra.objects
        .select_for_update()
        .select_related("ubicacion")
        .get(pk=orden_id)
    )

    # Validar estado.
    if orden.estado != "PENDIENTE":

        raise ValidationError(
            "Esta orden ya fue recepcionada "
            "o no se encuentra pendiente."
        )

    # Obtener detalles.
    detalles = list(
        orden.detalles
        .select_related("insumo")
        .order_by("insumo_id")
    )

    if not detalles:

        raise ValidationError(
            "No se puede recepcionar una orden sin detalles."
        )

    # Validar cantidades.
    for detalle in detalles:

        if detalle.cantidad <= 0:

            raise ValidationError(
                f"La cantidad del insumo "
                f"{detalle.insumo.nombre} no es válida."
            )

    # Validar bodega central.
    bodega_central = obtener_bodega_central()

    if orden.ubicacion_id != bodega_central.pk:

        raise ValidationError(
            "La orden no pertenece a la bodega central."
        )

    # Bloquear la bodega.
    # Esto serializa las recepciones que utilizan
    # la misma ubicación central.
    ubicacion = (
        Ubicacion.objects
        .select_for_update()
        .get(pk=bodega_central.pk)
    )

    # Protección adicional contra movimientos duplicados.
    detalle_ids = [
        detalle.pk for detalle in detalles
    ]

    movimientos_existentes = (
        MovimientoInventario.objects
        .filter(
            detalle_orden_compra_id__in=detalle_ids
        )
        .exists()
    )

    if movimientos_existentes:

        raise ValidationError(
            "Se encontraron movimientos previamente "
            "registrados para esta orden. "
            "Se requiere revisar su trazabilidad."
        )

    # Procesar cada insumo.
    for detalle in detalles:

        stock, creado = (
            StockInsumo.objects
            .select_for_update()
            .get_or_create(
                ubicacion=ubicacion,
                insumo=detalle.insumo,
                defaults={
                    "cantidad": Decimal("0.00")
                }
            )
        )

        # Actualizar stock.
        stock.cantidad += detalle.cantidad

        stock.save(
            update_fields=[
                "cantidad",
                "updated_at",
            ]
        )

        # Registrar movimiento trazable.
        MovimientoInventario.objects.create(
            insumo=detalle.insumo,
            ubicacion=ubicacion,
            detalle_orden_compra=detalle,
            usuario=usuario,
            tipo_movimiento="ENTRADA",
            cantidad=detalle.cantidad,
            comentario=(
                f"Recepción de OC {orden.numero} "
                f"| Proveedor: {orden.proveedor.nombre}"
            )
        )

    # Actualizar orden.
    orden.total = orden.calcular_total()

    orden.estado = "RECEPCIONADA"

    orden.fecha_recepcion = timezone.now()

    orden.save(
        update_fields=[
            "total",
            "estado",
            "fecha_recepcion",
            "updated_at",
        ]
    )

    return orden
