from django.db import models
from core.models import BaseModel
from django.core.exceptions import ValidationError

class CategoriaProducto(BaseModel):
    """
    Categoría comercial de productos (e.g. Bidones, Packs, Servicios).
    Hereda de BaseModel, por lo que incluye campos comunes definidos en tu proyecto.
    """
    nombre = models.CharField(max_length=50)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "Categoría de producto"
        verbose_name_plural = "Categorías de productos"

    def __str__(self) -> str:
        return self.nombre


class Producto(BaseModel):
    """
    Producto comercial disponible para venta al público.
    Ej: Bidón 20L, Pack 3×20L, etc.
    """
    nombre = models.CharField(max_length=100)

    categoria = models.ForeignKey(
        CategoriaProducto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="productos",
        help_text="Categoría comercial del producto (opcional).",
    )

    descripcion = models.TextField(
        blank=True,
        help_text="Descripción breve del producto.",
    )

    presentacion_litros = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text="Capacidad del envase en litros (ej. 10, 20, 19.5).",
    )

    precio_lista = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Precio de venta en pesos chilenos.",
    )

    image = models.ImageField(
        upload_to="productos/",
        blank=True,
        null=True,
        help_text="Imagen del producto (opcional).",
    )

    class Meta:
        ordering = ["nombre", "presentacion_litros"]
        verbose_name = "Producto"
        verbose_name_plural = "Productos"

    def __str__(self) -> str:
        return f"{self.nombre} ({self.presentacion_litros}L)"

class ComponenteProducto(models.Model):
    """
    Define los productos físicos que componen
    un producto comercial o promoción.
    """

    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name="componentes"
    )

    componente = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT,
        related_name="usado_en_promociones"
    )

    cantidad = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["producto", "componente"],
                name="uq_componente_producto"
            )
        ]

    def clean(self):
        if self.producto_id == self.componente_id:
            raise ValidationError(
                "Un producto no puede componerse de sí mismo."
            )

        if ComponenteProducto.objects.filter(
            producto_id=self.componente_id
        ).exists():
            raise ValidationError(
                "No se permiten promociones compuestas dentro de otras promociones."
            )

        if ComponenteProducto.objects.filter(
            componente_id=self.producto_id
        ).exclude(pk=self.pk).exists():
            raise ValidationError(
                "Un producto utilizado como componente no puede convertirse en compuesto."
            )

        if self.cantidad < 1:
            raise ValidationError(
                "La cantidad del componente debe ser mayor a cero."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.producto.nombre}: "
            f"{self.cantidad} x {self.componente.nombre}"
        )