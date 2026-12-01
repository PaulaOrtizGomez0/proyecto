from django.conf import settings
from django.db import models
from django.db.models import Q
from django.core.validators import MinValueValidator
from core.models import BaseModel


class CategoriaGasto(BaseModel):

    class Naturaleza(models.TextChoices):
        FIJO = "FIJO", "Fijo"
        VARIABLE = "VARIABLE", "Variable"
        MIXTO = "MIXTO", "Mixto"

    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)
    naturaleza = models.CharField(
        max_length=10,
        choices=Naturaleza.choices,
        default=Naturaleza.FIJO
    )

    def __str__(self):
        return self.nombre


class GastoRecurrente(BaseModel):

    class Frecuencia(models.TextChoices):
        MENSUAL = "MENSUAL", "Mensual"
        TRIMESTRAL = "TRIMESTRAL", "Trimestral"
        SEMESTRAL = "SEMESTRAL", "Semestral"
        ANUAL = "ANUAL", "Anual"

    categoria = models.ForeignKey(
        CategoriaGasto,
        on_delete=models.PROTECT,
        related_name="recurrentes"
    )
    nombre = models.CharField(max_length=150)
    monto_estimado = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(1)]
    )
    frecuencia = models.CharField(
        max_length=15,
        choices=Frecuencia.choices
    )
    vigente_desde = models.DateField()
    vigente_hasta = models.DateField(null=True, blank=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(monto_estimado__gt=0),
                name="fin_recurrente_monto_positivo"
            ),
            models.CheckConstraint(
                condition=(
                    Q(vigente_hasta__isnull=True) |
                    Q(vigente_hasta__gte=models.F("vigente_desde"))
                ),
                name="fin_recurrente_fechas_validas"
            ),
        ]

    def __str__(self):
        return self.nombre


class GastoOperacional(BaseModel):

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        PAGADO = "PAGADO", "Pagado"
        ANULADO = "ANULADO", "Anulado"

    class Origen(models.TextChoices):
        REAL = "REAL", "Real"
        SIMULADO = "SIMULADO", "Simulado"

    categoria = models.ForeignKey(
        CategoriaGasto,
        on_delete=models.PROTECT,
        related_name="gastos"
    )
    recurrente = models.ForeignKey(
        GastoRecurrente,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="gastos_generados"
    )
    periodo = models.DateField(null=True, blank=True)
    concepto = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    monto = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(1)]
    )
    fecha_devengo = models.DateField(db_index=True)
    fecha_pago = models.DateField(
        null=True,
        blank=True,
        db_index=True
    )
    estado = models.CharField(
        max_length=15,
        choices=Estado.choices,
        default=Estado.PENDIENTE
    )
    origen = models.CharField(
        max_length=10,
        choices=Origen.choices
    )
    comprobante = models.CharField(max_length=150, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    observaciones = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha_devengo", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(monto__gt=0),
                name="fin_gasto_monto_positivo"
            ),
            models.CheckConstraint(
                condition=(
                    Q(estado="PAGADO", fecha_pago__isnull=False) |
                    (~Q(estado="PAGADO") & Q(fecha_pago__isnull=True))
                ),
                name="fin_gasto_estado_pago_valido"
            ),
            models.CheckConstraint(
                condition=(
                    Q(recurrente__isnull=True, periodo__isnull=True) |
                    Q(recurrente__isnull=False, periodo__isnull=False)
                ),
                name="fin_gasto_periodo_valido"
            ),
            models.UniqueConstraint(
                fields=["recurrente", "periodo", "origen"],
                condition=Q(recurrente__isnull=False),
                name="fin_gasto_recurrente_unico"
            ),
        ]

    def __str__(self):
        return f"{self.concepto} - ${self.monto}"


class ParametroFinanciero(BaseModel):

    codigo = models.CharField(max_length=80)
    nombre = models.CharField(max_length=150)
    monto = models.DecimalField(
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(0)]
    )
    vigente_desde = models.DateField()
    vigente_hasta = models.DateField(null=True, blank=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["codigo", "vigente_desde"],
                name="fin_parametro_vigencia_unica"
            ),
            models.CheckConstraint(
                condition=Q(monto__gte=0),
                name="fin_parametro_monto_valido"
            ),
            models.CheckConstraint(
                condition=(
                    Q(vigente_hasta__isnull=True) |
                    Q(vigente_hasta__gte=models.F("vigente_desde"))
                ),
                name="fin_parametro_fechas_validas"
            ),
        ]

    def __str__(self):
        return self.nombre

