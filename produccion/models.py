
# produccion/models.py

from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator

from core.models import BaseModel


class LoteProduccion(BaseModel):

    fecha = models.DateField()

    hora_inicio = models.TimeField(
        null=True,
        blank=True
    )

    hora_fin = models.TimeField(
        null=True,
        blank=True
    )

    estanque = models.ForeignKey(
        "planta.Estanque",
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    litros = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    estado = models.CharField(
        max_length=20,
        choices=[
            ("PENDIENTE", "Pendiente"),
            ("EN_PROCESO", "En proceso"),
            ("FINALIZADO", "Finalizado"),
        ],
        default="PENDIENTE"
    )

    observaciones = models.TextField(blank=True)

    def __str__(self):
        return f"Lote {self.id} - {self.fecha}"

    @property
    def litros_producidos(self):
        return self.litros


class ConsumoInsumoProduccion(BaseModel):

    lote = models.ForeignKey(
        LoteProduccion,
        on_delete=models.PROTECT,
        related_name="consumos"
    )

    insumo = models.ForeignKey(
        "inventario.Insumo",
        on_delete=models.PROTECT,
        related_name="consumos_produccion"
    )

    ubicacion = models.ForeignKey(
        "inventario.Ubicacion",
        on_delete=models.PROTECT,
        related_name="consumos_produccion"
    )

    movimiento = models.OneToOneField(
        "inventario.MovimientoInventario",
        on_delete=models.PROTECT,
        related_name="consumo_produccion"
    )

    cantidad = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    observaciones = models.CharField(
        max_length=255,
        blank=True
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Consumo de producción"
        verbose_name_plural = "Consumos de producción"

    def __str__(self):
        return (
            f"Lote #{self.lote_id} - "
            f"{self.insumo.nombre}: {self.cantidad}"
        )


class DetalleProduccion(BaseModel):
    """
    Registra los productos físicos elaborados
    durante un lote de producción.
    """

    lote = models.ForeignKey(
        LoteProduccion,
        on_delete=models.PROTECT,
        related_name="detalles_productos"
    )

    producto = models.ForeignKey(
        "productos.Producto",
        on_delete=models.PROTECT,
        related_name="detalles_produccion"
    )

    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    class Meta:
        ordering = ["producto__nombre"]

        verbose_name = "Detalle de producción"
        verbose_name_plural = "Detalles de producción"

        constraints = [
            models.UniqueConstraint(
                fields=["lote", "producto"],
                name="uq_detalle_produccion_lote_producto"
            )
        ]

    def clean(self):
        super().clean()

        if self.lote_id and self.lote.estado != "EN_PROCESO":
            raise ValidationError(
                "Solo se pueden registrar productos "
                "en lotes que estén en proceso."
            )

        if self.producto_id:

            if not self.producto.activo:
                raise ValidationError(
                    "No se pueden producir productos inactivos."
                )

            if self.producto.componentes.exists():
                raise ValidationError(
                    "No se pueden registrar packs ni promociones "
                    "como productos elaborados."
                )

        if self.cantidad is not None and self.cantidad < 1:
            raise ValidationError(
                "La cantidad producida debe ser mayor a cero."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"Lote #{self.lote_id} | "
            f"{self.producto.nombre} | "
            f"{self.cantidad} unidades"
        )
