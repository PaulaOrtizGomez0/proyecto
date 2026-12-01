from django.conf import settings
from django.db import models
from django.db.models import Q
from django.core.validators import MinValueValidator
from core.models import BaseModel


class EtapaFiltracion(BaseModel):

    orden = models.PositiveSmallIntegerField(
        unique=True,
        validators=[MinValueValidator(1)]
    )
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)

    class Meta:
        ordering = ["orden"]

    def __str__(self):
        return f"{self.orden}. {self.nombre}"


class ComponenteFiltracion(BaseModel):

    etapa = models.ForeignKey(
        EtapaFiltracion,
        on_delete=models.PROTECT,
        related_name="componentes"
    )
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)

    frecuencia_meses = models.PositiveSmallIntegerField(
        default=3,
        validators=[MinValueValidator(1)]
    )

    marca = models.CharField(max_length=100, blank=True)
    modelo = models.CharField(max_length=100, blank=True)
    fecha_instalacion = models.DateField(null=True, blank=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        ordering = ["etapa__orden", "codigo"]
        constraints = [
            models.CheckConstraint(
                condition=Q(frecuencia_meses__gt=0),
                name="mant_frecuencia_positiva"
            )
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"


class Mantenimiento(BaseModel):

    class Tipo(models.TextChoices):
        PREVENTIVO = "PREVENTIVO", "Preventivo"
        CORRECTIVO = "CORRECTIVO", "Correctivo"
        INSPECCION = "INSPECCION", "Inspeccion"
        ANTECEDENTE = "ANTECEDENTE", "Registro historico"

    class Origen(models.TextChoices):
        REAL = "REAL", "Real"
        SIMULADO = "SIMULADO", "Simulado"

    fecha = models.DateField(db_index=True)

    tipo = models.CharField(
        max_length=20,
        choices=Tipo.choices,
        default=Tipo.PREVENTIVO
    )

    origen = models.CharField(
        max_length=10,
        choices=Origen.choices
    )

    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="mantenciones_realizadas",
        null=True,
        blank=True
    )

    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="mantenciones_registradas"
    )

    costo_total = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)]
    )

    gasto_financiero = models.OneToOneField(
        "finanzas.GastoOperacional",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mantenimiento"
    )

    observaciones = models.TextField(blank=True)
    motivo_anulacion = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(costo_total__isnull=True) |
                    Q(costo_total__gte=0)
                ),
                name="mant_costo_no_negativo"
            )
        ]

    def __str__(self):
        return f"Mantencion {self.pk} - {self.fecha}"


class DetalleMantenimiento(BaseModel):

    class Accion(models.TextChoices):
        LIMPIEZA = "LIMPIEZA", "Limpieza"
        REEMPLAZO = "REEMPLAZO", "Reemplazo"
        INSPECCION = "INSPECCION", "Inspeccion"
        DESINFECCION = "DESINFECCION", "Desinfeccion"
        REPARACION = "REPARACION", "Reparacion"
        COMPLETO = "COMPLETO", "Mantenimiento completo"
        OTRO = "OTRO", "Otro"

    mantenimiento = models.ForeignKey(
        Mantenimiento,
        on_delete=models.PROTECT,
        related_name="detalles"
    )

    componente = models.ForeignKey(
        ComponenteFiltracion,
        on_delete=models.PROTECT,
        related_name="historial"
    )

    accion = models.CharField(
        max_length=20,
        choices=Accion.choices
    )

    descripcion = models.TextField(blank=True)
    repuestos_utilizados = models.TextField(blank=True)

    reinicia_ciclo = models.BooleanField(
        default=False,
        help_text="Indica si la intervencion reinicia el plazo preventivo."
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["mantenimiento", "componente"],
                name="mant_componente_intervencion_unica"
            )
        ]

    def __str__(self):
        return f"{self.componente.nombre} - {self.mantenimiento.fecha}"

