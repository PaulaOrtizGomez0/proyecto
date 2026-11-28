
# inventario/services.py

from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    Ubicacion,
    StockProducto,
    MovimientoStockProducto,
)

from productos.models import Producto
from ventas.models import Pedido


def obtener_bodega_central():
    """
    Obtiene la única bodega central activa.
    """

    bodegas = Ubicacion.objects.filter(
        tipo="BODEGA",
        activo=True
    )

    if bodegas.count() != 1:
        raise ValidationError(
            "Debe existir exactamente una bodega central activa."
        )

    return bodegas.get()


@transaction.atomic
def registrar_movimiento_stock_producto(
    producto,
    cantidad,
    tipo_movimiento,
    usuario=None,
    comentario="",
    pedido=None,
    ubicacion=None,
    lote_produccion=None
):
    """
    Registra una entrada o salida y actualiza el stock
    dentro de una misma transacción.

    Permite identificar el pedido o lote de producción
    que originó el movimiento.
    """

    if not isinstance(cantidad, int) or cantidad <= 0:
        raise ValidationError(
            "La cantidad debe ser un entero mayor a cero."
        )

    if tipo_movimiento not in ("ENTRADA", "SALIDA"):
        raise ValidationError(
            "Tipo de movimiento no válido."
        )

    if pedido is not None and lote_produccion is not None:
        raise ValidationError(
            "Un movimiento no puede estar asociado "
            "simultáneamente a un pedido y a un lote."
        )

    if lote_produccion is not None:
        if tipo_movimiento != "ENTRADA":
            raise ValidationError(
                "Los lotes de producción solamente pueden "
                "originar entradas de inventario."
            )

        if lote_produccion.estado != "EN_PROCESO":
            raise ValidationError(
                "El lote debe estar en proceso para registrar "
                "su producción en inventario."
            )

    if ubicacion is None:
        ubicacion = obtener_bodega_central()

    stock, creado = (
        StockProducto.objects.select_for_update().get_or_create(
            producto=producto,
            ubicacion=ubicacion,
            defaults={"cantidad": 0}
        )
    )

    if tipo_movimiento == "SALIDA":

        if stock.cantidad < cantidad:
            raise ValidationError(
                f"Stock insuficiente de {producto.nombre}. "
                f"Disponible: {stock.cantidad}. "
                f"Necesario: {cantidad}."
            )

        stock.cantidad -= cantidad

    else:
        stock.cantidad += cantidad

    stock.save(
        update_fields=["cantidad", "updated_at"]
    )

    movimiento = MovimientoStockProducto.objects.create(
        producto=producto,
        ubicacion=ubicacion,
        pedido=pedido,
        lote_produccion=lote_produccion,
        usuario=usuario,
        tipo_movimiento=tipo_movimiento,
        cantidad=cantidad,
        comentario=comentario
    )

    return movimiento


@transaction.atomic
def descontar_stock_por_entrega(pedido, usuario=None):
    """
    Descuenta los productos físicos correspondientes
    cuando un pedido se entrega.

    Evita movimientos duplicados.
    """

    pedido = Pedido.objects.select_for_update().get(
        pk=pedido.pk
    )

    movimiento_existente = (
        MovimientoStockProducto.objects.filter(
            pedido=pedido,
            tipo_movimiento="SALIDA"
        ).exists()
    )

    if movimiento_existente:
        return False

    if pedido.estado != "EN_RUTA":
        raise ValidationError(
            "Solo se puede descontar stock de pedidos en ruta."
        )

    detalles = list(
        pedido.detalles
        .select_related("producto")
        .prefetch_related("producto__componentes__componente")
    )

    if not detalles:
        raise ValidationError(
            "El pedido no contiene productos."
        )

    cantidades = defaultdict(int)

    # Descomponer promociones en productos físicos.
    for detalle in detalles:

        componentes = list(
            detalle.producto.componentes.all()
        )

        if componentes:

            for componente in componentes:

                if componente.componente.componentes.exists():
                    raise ValidationError(
                        "No se permiten promociones anidadas."
                    )

                cantidades[componente.componente_id] += (
                    detalle.cantidad * componente.cantidad
                )

        else:

            cantidades[detalle.producto_id] += detalle.cantidad

    bodega = obtener_bodega_central()

    productos = Producto.objects.in_bulk(
        cantidades.keys()
    )

    # Registrar todas las salidas.
    # Si una falla, se revierte toda la operación.
    for producto_id, cantidad in sorted(cantidades.items()):

        producto = productos.get(producto_id)

        if producto is None:
            raise ValidationError(
                f"No se encontró el producto {producto_id}."
            )

        registrar_movimiento_stock_producto(
            producto=producto,
            cantidad=cantidad,
            tipo_movimiento="SALIDA",
            usuario=usuario,
            pedido=pedido,
            ubicacion=bodega,
            comentario=(
                f"Salida automática por entrega "
                f"del pedido {pedido.numero}"
            )
        )

    return True
