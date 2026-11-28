
# inventario/models.py

from django.db import models
from core.models import BaseModel
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db.models import Q


class Ubicacion(BaseModel):

    TIPO_CHOICES = [
        ("BODEGA", "Bodega"),
        ("PLANTA", "Planta"),
        ("PROCESO", "Proceso"),
        ("ESTANQUE", "Estanque"),
        ("DESPACHO", "Despacho"),
    ]

    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)

    def __str__(self) -> str:
        return f"{self.codigo} - {self.nombre}"


class Insumo(BaseModel):

    TIPO_CHOICES = [
        ("FILTRO", "Filtro"),
        ("QUIMICO", "Químico"),
        ("ENVASE", "Envase"),
        ("OTRO", "Otro"),
    ]

    nombre = models.CharField(max_length=100)
    tipo_insumo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    unidad = models.CharField(
        max_length=20,
        help_text="Ej. unidad, kg, litro."
    )

    stock_min = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Stock mínimo recomendado."
    )

    def __str__(self) -> str:
        return self.nombre


class StockInsumo(BaseModel):

    ubicacion = models.ForeignKey(
        Ubicacion,
        on_delete=models.CASCADE,
        related_name="stocks_insumo"
    )

    insumo = models.ForeignKey(
        Insumo,
        on_delete=models.CASCADE,
        related_name="stocks"
    )

    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    class Meta:
        unique_together = ("ubicacion", "insumo")

    def __str__(self) -> str:
        return f"{self.insumo} @ {self.ubicacion}: {self.cantidad}"


class StockProducto(BaseModel):
    """
    Stock de productos terminados (bidones) por ubicación.
    Corresponde al StockProducto del MER.
    """

    producto = models.ForeignKey(
        "productos.Producto",
        on_delete=models.CASCADE,
        related_name="stocks"
    )

    ubicacion = models.ForeignKey(
        Ubicacion,
        on_delete=models.CASCADE,
        related_name="stocks_producto"
    )

    cantidad = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("producto", "ubicacion")

    def __str__(self) -> str:
        return f"{self.producto} @ {self.ubicacion}: {self.cantidad}"


class MovimientoInventario(BaseModel):

    TIPO_MOV_CHOICES = [
        ("ENTRADA", "Entrada"),
        ("SALIDA", "Salida"),
        ("AJUSTE", "Ajuste"),
    ]

    insumo = models.ForeignKey(
        Insumo,
        on_delete=models.PROTECT,
        related_name="movimientos"
    )

    ubicacion = models.ForeignKey(
        Ubicacion,
        on_delete=models.PROTECT,
        related_name="movimientos"
    )

    # Detalle de la orden que originó la entrada.
    detalle_orden_compra = models.ForeignKey(
        "compras.DetalleOrdenCompra",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_inventario"
    )

    # Usuario responsable del movimiento.
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movimientos_insumo"
    )

    tipo_movimiento = models.CharField(
        max_length=10,
        choices=TIPO_MOV_CHOICES
    )

    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    comentario = models.CharField(
        max_length=255,
        blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["detalle_orden_compra"],
                condition=Q(detalle_orden_compra__isnull=False),
                name="uq_mov_inv_detalle_compra"
            )
        ]

        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.tipo_movimiento} | "
            f"{self.insumo.nombre} | "
            f"{self.cantidad}"
        )


class MovimientoStockProducto(BaseModel):

    TIPO_CHOICES = [
        ("ENTRADA", "Entrada"),
        ("SALIDA", "Salida"),
    ]

    producto = models.ForeignKey(
        "productos.Producto",
        on_delete=models.PROTECT,
        related_name="movimientos_stock"
    )

    ubicacion = models.ForeignKey(
        Ubicacion,
        on_delete=models.PROTECT,
        related_name="movimientos_stock_producto"
    )

    # Pedido que origina una salida de inventario.
    pedido = models.ForeignKey(
        "ventas.Pedido",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_stock"
    )

    # Lote de producción que origina una entrada de inventario.
    lote_produccion = models.ForeignKey(
        "produccion.LoteProduccion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_stock"
    )

    # Usuario responsable del movimiento.
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    tipo_movimiento = models.CharField(
        max_length=10,
        choices=TIPO_CHOICES
    )

    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    comentario = models.CharField(
        max_length=255,
        blank=True
    )

    class Meta:

        constraints = [
            # Evitar movimientos duplicados por pedido y producto.
            models.UniqueConstraint(
                fields=["pedido", "producto"],
                condition=Q(pedido__isnull=False),
                name="uq_mov_stock_producto_pedido"
            ),

            # Evitar entradas duplicadas por lote y producto.
            models.UniqueConstraint(
                fields=["lote_produccion", "producto"],
                condition=Q(lote_produccion__isnull=False),
                name="uq_mov_stock_producto_lote"
            ),
        ]

        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.tipo_movimiento} | "
            f"{self.producto.nombre} | "
            f"{self.cantidad}"
        )
