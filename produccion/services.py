
# produccion/services.py

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import (
    LoteProduccion,
    ConsumoInsumoProduccion,
    DetalleProduccion,
)

from inventario.models import (
    StockInsumo,
    MovimientoInventario,
    MovimientoStockProducto,
)

from inventario.services import (
    obtener_bodega_central,
    registrar_movimiento_stock_producto,
)

from productos.models import Producto


# =====================================================
# 1. REGISTRAR CONSUMO DE INSUMOS
# =====================================================

@transaction.atomic
def registrar_consumo(
    *,
    lote,
    insumo,
    ubicacion,
    cantidad,
    observaciones=""
):
    """
    Registra el consumo de un insumo durante un lote
    y descuenta automáticamente las existencias.
    """

    try:
        cantidad = Decimal(str(cantidad))

    except (InvalidOperation, TypeError, ValueError):

        raise ValidationError(
            "La cantidad ingresada no es válida."
        )

    if not cantidad.is_finite() or cantidad <= 0:

        raise ValidationError(
            "La cantidad debe ser mayor que cero."
        )

    if cantidad != cantidad.quantize(Decimal("0.01")):

        raise ValidationError(
            "La cantidad admite máximo dos decimales."
        )

    if len(observaciones) > 255:

        raise ValidationError(
            "Las observaciones no pueden superar 255 caracteres."
        )

    lote = (
        LoteProduccion.objects
        .select_for_update()
        .get(pk=lote.pk)
    )

    if lote.estado != "EN_PROCESO":

        raise ValidationError(
            "Solo se pueden registrar consumos "
            "en lotes en proceso."
        )

    if not insumo.activo:

        raise ValidationError(
            "El insumo está inactivo."
        )

    if not ubicacion.activo:

        raise ValidationError(
            "La ubicación está inactiva."
        )

    stock = (
        StockInsumo.objects
        .select_for_update()
        .filter(
            insumo=insumo,
            ubicacion=ubicacion
        )
        .first()
    )

    if stock is None:

        raise ValidationError(
            "No existe stock registrado para este insumo "
            "en la ubicación seleccionada."
        )

    if stock.cantidad < cantidad:

        raise ValidationError(
            f"Stock insuficiente. Disponible: "
            f"{stock.cantidad} {insumo.unidad}."
        )

    stock.cantidad -= cantidad

    stock.save(
        update_fields=[
            "cantidad",
            "updated_at",
        ]
    )

    movimiento = MovimientoInventario.objects.create(
        insumo=insumo,
        ubicacion=ubicacion,
        tipo_movimiento="SALIDA",
        cantidad=cantidad,
        comentario=(
            f"Consumo producción lote #{lote.pk}"
            + (
                f" | {observaciones}"
                if observaciones
                else ""
            )
        )[:255]
    )

    consumo = ConsumoInsumoProduccion.objects.create(
        lote=lote,
        insumo=insumo,
        ubicacion=ubicacion,
        movimiento=movimiento,
        cantidad=cantidad,
        observaciones=observaciones
    )

    return consumo


# =====================================================
# 2. REGISTRAR PRODUCTOS ENVASADOS
# =====================================================

@transaction.atomic
def registrar_detalle_produccion(
    *,
    lote,
    producto,
    cantidad
):
    """
    Registra la cantidad total envasada de un producto
    durante un lote.

    Si el producto ya tiene un detalle en ese lote,
    actualiza la cantidad total en lugar de duplicarlo.

    No modifica todavía el inventario.
    """

    if type(cantidad) is not int or cantidad <= 0:

        raise ValidationError(
            "La cantidad debe ser un entero mayor a cero."
        )

    lote = (
        LoteProduccion.objects
        .select_for_update()
        .get(pk=lote.pk)
    )

    if lote.estado != "EN_PROCESO":

        raise ValidationError(
            "Solo se pueden registrar productos "
            "en lotes en proceso."
        )

    if not lote.activo:

        raise ValidationError(
            "El lote está inactivo."
        )

    try:

        producto = (
            Producto.objects
            .select_for_update()
            .get(pk=producto.pk)
        )

    except Producto.DoesNotExist:

        raise ValidationError(
            "El producto seleccionado no existe."
        )

    if not producto.activo:

        raise ValidationError(
            "El producto está inactivo."
        )

    if producto.componentes.exists():

        raise ValidationError(
            "No se pueden registrar packs ni promociones "
            "como productos elaborados."
        )

    detalle, creado = (
        DetalleProduccion.objects.update_or_create(
            lote=lote,
            producto=producto,
            defaults={
                "cantidad": cantidad,
                "activo": True,
            }
        )
    )

    return detalle


# =====================================================
# 3. FINALIZAR LOTE Y ACTUALIZAR INVENTARIO
# =====================================================

@transaction.atomic
def finalizar_lote(
    *,
    lote,
    usuario=None
):
    """
    Finaliza un lote y registra automáticamente
    las entradas de productos terminados en inventario.

    Toda la operación se ejecuta dentro de una transacción.

    Si falla una entrada, se revierten todos los cambios.
    """

    lote = (
        LoteProduccion.objects
        .select_for_update()
        .get(pk=lote.pk)
    )

    if lote.estado != "EN_PROCESO":

        raise ValidationError(
            "Solo se pueden finalizar lotes en proceso."
        )

    if not lote.activo:

        raise ValidationError(
            "No se puede finalizar un lote inactivo."
        )

    detalles = list(
        DetalleProduccion.objects
        .filter(
            lote=lote,
            activo=True
        )
        .select_related("producto")
        .order_by("producto_id")
    )

    if not detalles:

        raise ValidationError(
            "No se puede finalizar el lote porque "
            "no tiene productos envasados registrados."
        )

    # Evitar movimientos duplicados.

    if MovimientoStockProducto.objects.filter(
        lote_produccion=lote
    ).exists():

        raise ValidationError(
            "Este lote ya tiene movimientos de inventario "
            "registrados. Revise su trazabilidad."
        )

    # Validar todos los productos antes de actualizar stock.

    for detalle in detalles:

        if not detalle.producto.activo:

            raise ValidationError(
                f"El producto {detalle.producto.nombre} "
                "está inactivo."
            )

        if detalle.producto.componentes.exists():

            raise ValidationError(
                f"El producto {detalle.producto.nombre} "
                "es una promoción y no puede ingresar "
                "como producto fabricado."
            )

        if detalle.cantidad <= 0:

            raise ValidationError(
                "Existe una cantidad de producción inválida."
            )

    # Obtener la bodega central.

    bodega = obtener_bodega_central()

    movimientos = []

    # Registrar una entrada por cada producto físico.

    for detalle in detalles:

        movimiento = registrar_movimiento_stock_producto(
            producto=detalle.producto,
            cantidad=detalle.cantidad,
            tipo_movimiento="ENTRADA",
            usuario=usuario,
            ubicacion=bodega,
            lote_produccion=lote,
            comentario=(
                f"Entrada automática por finalización "
                f"del lote #{lote.pk}"
            )
        )

        movimientos.append(movimiento)

    # Finalizar después de registrar todas las entradas.

    lote.estado = "FINALIZADO"

    lote.hora_fin = (
        timezone.localtime()
        .time()
        .replace(microsecond=0)
    )

    lote.save(
        update_fields=[
            "estado",
            "hora_fin",
            "updated_at",
        ]
    )

    return movimientos
