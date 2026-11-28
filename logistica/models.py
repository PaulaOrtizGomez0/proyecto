
# logistica/models.py

from django.db import models
from django.conf import settings

from core.models import BaseModel


class Vehiculo(BaseModel):
    patente = models.CharField(max_length=10, unique=True)
    marca_modelo = models.CharField(max_length=100)
    capacidad_carga_kg = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.patente} - {self.marca_modelo}"


class RutaEntrega(BaseModel):

    ESTADO_CHOICES = [
        ("ASIGNADA", "Asignada"),
        ("CARGADA", "Cargada"),
        ("EN_CAMINO", "En camino"),
        ("ENTREGADA", "Entregada"),
    ]

    fecha = models.DateField()

    vehiculo = models.ForeignKey(
        Vehiculo,
        on_delete=models.PROTECT,
        related_name="rutas"
    )

    conductor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="rutas_conducidas"
    )

    estado = models.CharField(
        max_length=20,
        choices=ESTADO_CHOICES,
        default="ASIGNADA"
    )

    def __str__(self):
        return (
            f"Ruta {self.id} - "
            f"{self.fecha} - "
            f"{self.vehiculo.patente}"
        )


class RutaPedido(BaseModel):

    ruta = models.ForeignKey(
        RutaEntrega,
        on_delete=models.CASCADE,
        related_name="ruta_pedidos"
    )

    pedido = models.ForeignKey(
        "ventas.Pedido",
        on_delete=models.PROTECT,
        related_name="rutas"
    )

    fecha_hora_estado = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["pedido"],
                name="uq_pedido_una_sola_ruta"
            )
        ]

    def __str__(self):
        return f"Ruta {self.ruta_id} - Pedido {self.pedido_id}"
