# ventas/services.py

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, Iterable, Iterator
import uuid
from collections import defaultdict

from django.core.exceptions import ValidationError

from django.db import transaction
from django.utils import timezone

from clientes.models import Cliente, SectorEntrega
from productos.models import Producto
from core.utils.rut import calcular_dv, validar_rut_completo

from .models import Pedido, DetallePedido


# =====================================================
# CARRITO DE COMPRAS POR SESIÓN
# =====================================================

class CartService:
    """
    Carrito de compras basado en sesiones Django.

    Estructura:
    {
        "producto_id": {
            "cantidad": 2
        }
    }
    """

    SESSION_KEY = "cart"

    def __init__(self, request):
        self.request = request
        self.session = request.session

        cart = self.session.get(self.SESSION_KEY)

        if not isinstance(cart, dict):
            cart = {}
            self.session[self.SESSION_KEY] = cart

        self.cart: Dict[str, Dict[str, Any]] = cart

    def add(self, producto_id: int, cantidad: int = 1):
        producto_id = int(producto_id)
        cantidad = int(cantidad)

        if producto_id <= 0 or cantidad <= 0:
            raise ValueError(
                "El producto y la cantidad deben ser válidos."
            )

        pid = str(producto_id)

        if pid not in self.cart:
            self.cart[pid] = {"cantidad": 0}

        self.cart[pid]["cantidad"] += cantidad

        self.save()

    def set(self, producto_id: int, cantidad: int):
        producto_id = int(producto_id)
        cantidad = max(1, int(cantidad))

        self.cart[str(producto_id)] = {
            "cantidad": cantidad
        }

        self.save()

    def remove(self, producto_id: int):
        pid = str(producto_id)

        if pid in self.cart:
            del self.cart[pid]
            self.save()

    def clear(self):
        self.session[self.SESSION_KEY] = {}
        self.cart = self.session[self.SESSION_KEY]
        self.save()

    def save(self):
        self.session.modified = True

    def __iter__(self) -> Iterator["CartLine"]:
        """
        Obtiene los productos activos del carrito.
        Los precios se consultan desde la base de datos.
        """

        productos_ids = []

        for pid in self.cart.keys():
            try:
                productos_ids.append(int(pid))
            except (ValueError, TypeError):
                continue

        productos = Producto.objects.filter(
            id__in=productos_ids,
            activo=True
        )

        productos_map = {
            producto.id: producto
            for producto in productos
        }

        for pid_str, data in self.cart.items():

            try:
                pid = int(pid_str)
                cantidad = int(data.get("cantidad", 1))
            except (ValueError, TypeError, AttributeError):
                continue

            producto = productos_map.get(pid)

            if not producto or cantidad < 1:
                continue

            precio = Decimal(
                str(producto.precio_lista or 0)
            )

            yield CartLine(
                producto=producto,
                cantidad=cantidad,
                precio_unitario=precio
            )

    def total(self) -> Decimal:
        return sum(
            (line.subtotal for line in self),
            Decimal("0")
        )


# =====================================================
# LÍNEA DEL CARRITO
# =====================================================

@dataclass
class CartLine:

    producto: Producto
    cantidad: int
    precio_unitario: Decimal

    @property
    def subtotal(self) -> Decimal:
        return (
            Decimal(self.cantidad)
            * self.precio_unitario
        )


# =====================================================
# CLIENTES DEL CHECKOUT PÚBLICO
# =====================================================

def _get_or_create_cliente_publico(data):
    """
    Crea o reutiliza un cliente desde el checkout público.

    Con RUT:
        Busca el cliente por RUT y DV.

    Sin RUT:
        Crea un registro independiente con rut=None.
        No utiliza un RUT ficticio compartido.
    """

    nombre = data["nombre"].strip()
    correo = data["correo"].strip()
    telefono = data["telefono"].strip()
    direccion = data["direccion"].strip()

    sector: SectorEntrega = data["sector_entrega"]

    rut_numero = (
        data.get("rut_numero") or ""
    ).strip()

    datos_cliente = {
        "nombre": nombre,
        "direccion": direccion,
        "email": correo,
        "telefono": telefono,
        "sector_entrega": sector,
        "activo": True,
    }

    # ---------------------------------------------
    # CLIENTE CON RUT
    # ---------------------------------------------

    if rut_numero:

        dv = calcular_dv(rut_numero)

        if not dv or not validar_rut_completo(
            rut_numero,
            dv
        ):
            raise ValueError("El RUT ingresado no es válido.")

        cliente = Cliente.objects.filter(
            rut=rut_numero,
            dv=dv
        ).first()

        if cliente is None:

            cliente = Cliente.objects.create(
                rut=rut_numero,
                dv=dv,
                **datos_cliente
            )

        else:
            # Actualizar los datos de contacto del cliente.
            for campo, valor in datos_cliente.items():
                setattr(cliente, campo, valor)

            cliente.save()

        return cliente

    # ---------------------------------------------
    # CLIENTE SIN RUT
    # ---------------------------------------------

    return Cliente.objects.create(
        rut=None,
        dv="",
        **datos_cliente
    )


# =====================================================
# GENERACIÓN DE NÚMERO DE PEDIDO
# =====================================================

def _generar_numero_pedido():

    """
    Genera un número de pedido único.

    Formato:
    WEB + fecha/hora + identificador aleatorio.

    Longitud máxima: 20 caracteres.
    """

    for _ in range(10):

        timestamp = timezone.localtime().strftime(
            "%y%m%d%H%M%S"
        )

        identificador = uuid.uuid4().hex[:5].upper()

        numero = f"WEB{timestamp}{identificador}"

        if not Pedido.objects.filter(
            numero=numero
        ).exists():

            return numero

    raise RuntimeError(
        "No fue posible generar un número de pedido único."
    )


# =====================================================
# CREACIÓN DEL PEDIDO DESDE EL CARRITO
# =====================================================

@transaction.atomic
def crear_pedido_desde_carrito(
    cart: Iterable[Any],
    cleaned_data: dict,
    *, numero=None
) -> Pedido:

    """
    Registra un pedido web y sus respectivos detalles.

    IMPORTANTE:
    No genera lotes de producción automáticamente.
    Un pedido comercial no representa necesariamente
    una producción física realizada.
    """

    # 1. Obtener los productos del carrito.

    lineas = list(cart)

    if not lineas:
        raise ValueError(
            "No se puede registrar un pedido con el carrito vacío."
        )

    # 2. Validar cantidades y precios.

    for linea in lineas:

        if linea.cantidad <= 0:
            raise ValueError(
                "La cantidad de los productos debe ser mayor a cero."
            )

        if linea.precio_unitario < 0:
            raise ValueError(
                "El precio del producto no puede ser negativo."
            )

    # Validar bajo bloqueo antes de crear o modificar cualquier registro.
    validar_stock_checkout(lineas)

    # 3. Obtener o crear cliente.

    cliente = _get_or_create_cliente_publico(
        cleaned_data
    )

    sector = cleaned_data["sector_entrega"]

    forma_pago = cleaned_data.get(
        "forma_pago",
        "EFECTIVO"
    )

    comentarios = (
        cleaned_data.get("comentarios") or ""
    ).strip()

    if forma_pago not in dict(Pedido.FORMA_PAGO_CHOICES):
        raise ValueError(
            "La forma de pago seleccionada no es válida."
        )

    # 4. Calcular total comercial.

    total = sum(
        (linea.subtotal for linea in lineas),
        Decimal("0")
    )

    # 5. Crear pedido.

    pedido = Pedido.objects.create(
        numero=numero or _generar_numero_pedido(),
        cliente=cliente,
        sector_entrega=sector,
        fecha=timezone.localdate(),
        estado="PENDIENTE",
        total=total,
        origen="WEB",
        comentarios_cliente=comentarios,
        forma_pago=forma_pago
    )

    # 6. Crear detalles del pedido.

    for linea in lineas:

        DetallePedido.objects.create(
            pedido=pedido,
            producto=linea.producto,
            cantidad=linea.cantidad,
            precio_unitario=linea.precio_unitario
        )

    # 7. Registrar la creación dentro de la misma transacción.
    from auditoria.services import registrar_evento

    registrar_evento(
        "VENTAS",
        f"Nuevo pedido web {pedido.numero}. Cliente ID: {cliente.pk}. "
        f"Total ${pedido.total}.",
    )

    return pedido


ESTADOS_COMPROMETIDOS = ("PENDIENTE", "EN_RUTA")


def _cantidades_fisicas(lineas, *, validar_activo=False):
    """Descompone promociones y acumula sus productos físicos."""
    cantidades = defaultdict(int)
    productos = {}
    for linea in lineas:
        producto = linea.producto
        componentes = list(producto.componentes.all())
        if validar_activo and not producto.activo:
            raise ValidationError("Producto no disponible.")
        if linea.cantidad <= 0:
            raise ValidationError("La cantidad debe ser mayor a cero.")
        for fisico, cantidad in ([(c.componente, c.cantidad * linea.cantidad)
                                  for c in componentes] or [(producto, linea.cantidad)]):
            if cantidad <= 0 or fisico.componentes.exists():
                raise ValidationError("Composición de producto no válida.")
            if validar_activo and not fisico.activo:
                raise ValidationError("Producto físico no disponible.")
            cantidades[fisico.pk] += cantidad
            productos[fisico.pk] = fisico
    return cantidades, productos


def cantidades_comprometidas():
    """Calcula compromisos de pedidos aún no entregados ni cancelados."""
    detalles = DetallePedido.objects.filter(
        pedido__estado__in=ESTADOS_COMPROMETIDOS
    ).select_related("producto").prefetch_related("producto__componentes__componente")
    cantidades, _ = _cantidades_fisicas(detalles)
    return dict(cantidades)


def validar_stock_checkout(lineas):
    """Debe ejecutarse dentro de la transacción que crea el pedido.

    Bloquea las filas de stock físico en orden estable. Una segunda compra
    espera y consulta los compromisos nuevamente después de obtener el bloqueo.
    No descuenta stock ni crea movimientos de inventario.
    """
    from inventario.models import StockProducto
    from inventario.services import obtener_bodega_central

    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("La validación requiere una transacción activa.")

    bodega = obtener_bodega_central()
    cantidades, productos = _cantidades_fisicas(lineas, validar_activo=True)
    filas = list(StockProducto.objects.select_for_update().filter(
        ubicacion=bodega, producto_id__in=cantidades
    ).order_by("producto_id"))
    saldos = {fila.producto_id: fila.cantidad for fila in filas}
    comprometidos = cantidades_comprometidas()
    for pk, cantidad in cantidades.items():
        disponible = max(0, saldos.get(pk, 0) - comprometidos.get(pk, 0))
        if cantidad > disponible:
            raise ValidationError(
                f"Stock insuficiente de {productos[pk].nombre}. Disponible: {disponible}."
            )


@transaction.atomic
def crear_pedido_interno(cliente, sector, forma_pago, lineas, usuario, comentarios="", numero=None):
    lineas = list(lineas)
    if not lineas or forma_pago not in dict(Pedido.FORMA_PAGO_CHOICES):
        raise ValidationError("Debe indicar productos y una forma de pago válida.")
    if not cliente.activo or not sector.activo or cliente.sector_entrega_id != sector.pk:
        raise ValidationError("Cliente o sector no válido para este pedido.")
    # Los precios proceden exclusivamente del catálogo.
    lineas = [CartLine(l.producto, l.cantidad, l.producto.precio_lista) for l in lineas]
    if any(l.precio_unitario < 0 for l in lineas) or sum(l.subtotal for l in lineas) <= 0:
        raise ValidationError("El total debe ser positivo y los precios no negativos.")
    validar_stock_checkout(lineas)
    pedido = Pedido.objects.create(numero=numero or "INT" + uuid.uuid4().hex[:17].upper(),
        cliente=cliente, sector_entrega=sector, fecha=timezone.localdate(),
        estado="PENDIENTE", origen="INTERNO", forma_pago=forma_pago,
        comentarios_cliente=comentarios)
    for linea in lineas:
        DetallePedido.objects.create(pedido=pedido, producto=linea.producto,
            cantidad=linea.cantidad, precio_unitario=linea.precio_unitario)
    from auditoria.services import registrar_evento
    registrar_evento("VENTAS", f"Pedido interno {pedido.numero} creado por {usuario.get_username()} (ID: {usuario.pk})")
    return pedido


@transaction.atomic
def cancelar_pedido(pedido_id, usuario):
    from django.core.exceptions import PermissionDenied
    from inventario.models import MovimientoStockProducto
    from auditoria.services import registrar_evento
    if not usuario.is_authenticated or not (usuario.is_superuser or usuario.rol == "ADMIN"):
        raise PermissionDenied("No tienes permiso para cancelar pedidos.")
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    if pedido.estado != "PENDIENTE" or pedido.rutas.exists() or MovimientoStockProducto.objects.filter(pedido=pedido).exists():
        raise ValidationError("Solo se pueden cancelar pedidos pendientes sin ruta ni movimientos de stock.")
    pedido.estado = "CANCELADO"
    pedido.save(update_fields=["estado", "updated_at"])
    registrar_evento("VENTAS", f"Pedido {pedido.numero} cancelado por {usuario.get_username()} (ID: {usuario.pk})")
    return pedido
