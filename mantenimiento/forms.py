from django import forms
from django.utils import timezone

from .models import (
    ComponenteFiltracion,
    Mantenimiento,
    DetalleMantenimiento
)


class RegistroMantenimientoForm(forms.Form):

    componentes = forms.ModelMultipleChoiceField(
        queryset=ComponenteFiltracion.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        label="Componentes intervenidos",
        required=True
    )

    fecha = forms.DateField(
        label="Fecha de mantencion",
        initial=timezone.localdate,
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    tipo = forms.ChoiceField(
        label="Tipo de mantencion",
        choices=Mantenimiento.Tipo.choices,
        initial=Mantenimiento.Tipo.PREVENTIVO,
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    origen = forms.ChoiceField(
        label="Origen del registro",
        choices=Mantenimiento.Origen.choices,
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    accion = forms.ChoiceField(
        label="Trabajo realizado",
        choices=DetalleMantenimiento.Accion.choices,
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    reinicia_ciclo = forms.BooleanField(
        label="Reiniciar ciclo de mantenimiento preventivo",
        required=False,
        initial=False,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        ),
        help_text=(
            "Seleccionar solamente si el trabajo realizado "
            "cumple con la mantencion preventiva programada."
        )
    )

    repuestos_utilizados = forms.CharField(
        label="Repuestos utilizados",
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Filtros, sellos, membranas u otros."
            }
        )
    )

    costo_total = forms.DecimalField(
        label="Costo total de la mantencion (CLP)",
        required=False,
        min_value=0,
        max_digits=14,
        decimal_places=0,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "0",
                "step": "1",
                "placeholder": "Ejemplo: 40000"
            }
        )
    )

    observaciones = forms.CharField(
        label="Observaciones",
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Describe el trabajo realizado."
            }
        )
    )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["componentes"].queryset = (
            ComponenteFiltracion.objects
            .filter(activo=True, etapa__activo=True)
            .select_related("etapa")
            .order_by("etapa__orden", "codigo")
        )

        self.fields["fecha"].widget.attrs["max"] = (
            timezone.localdate().isoformat()
        )

    def clean_fecha(self):

        fecha = self.cleaned_data["fecha"]

        if fecha > timezone.localdate():
            raise forms.ValidationError(
                "No puedes registrar mantenciones futuras."
            )

        return fecha

    def clean(self):

        datos = super().clean()

        tipo = datos.get("tipo")
        accion = datos.get("accion")
        reinicia = datos.get("reinicia_ciclo")

        if reinicia and (
            tipo == Mantenimiento.Tipo.INSPECCION
            or accion == DetalleMantenimiento.Accion.INSPECCION
        ):
            self.add_error(
                "reinicia_ciclo",
                "Una inspeccion no puede reiniciar el ciclo preventivo."
            )

        if (
            tipo == Mantenimiento.Tipo.ANTECEDENTE
            and datos.get("costo_total") not in (None, 0)
        ):
            self.add_error(
                "costo_total",
                "Registra el antecedente sin generar un nuevo gasto."
            )

        return datos


class ConfigurarFrecuenciaForm(forms.Form):

    frecuencia_meses = forms.IntegerField(
        label="Frecuencia preventiva (meses)",
        min_value=1,
        max_value=120,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": 1,
                "max": 120,
                "step": 1
            }
        ),
        help_text=(
            "Define cada cuantos meses se debe realizar "
            "la mantencion preventiva del componente."
        )
    )

    motivo = forms.CharField(
        label="Motivo de la modificacion",
        required=True,
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Indica el motivo del cambio de frecuencia..."
                )
            }
        )
    )

    def clean_motivo(self):

        motivo = self.cleaned_data["motivo"].strip()

        if not motivo:
            raise forms.ValidationError(
                "Debes indicar el motivo de la modificacion."
            )

        return motivo


class AnularMantenimientoForm(forms.Form):

    motivo = forms.CharField(
        label="Motivo de la anulacion",
        required=True,
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Explica por que necesitas anular "
                    "esta mantencion..."
                )
            }
        )
    )

    confirmar = forms.BooleanField(
        label=(
            "Confirmo que deseo anular esta mantencion "
            "y actualizar el calendario preventivo."
        ),
        required=True,
        widget=forms.CheckboxInput(
            attrs={
                "class": "form-check-input"
            }
        )
    )

    def clean_motivo(self):

        motivo = self.cleaned_data["motivo"].strip()

        if not motivo:
            raise forms.ValidationError(
                "Debes indicar el motivo de la anulacion."
            )

        return motivo


from finanzas.models import GastoOperacional


class IntegracionFinancieraForm(forms.Form):

    operacion = forms.ChoiceField(
        label="Operacion financiera",
        choices=[
            ("VINCULAR", "Vincular gasto existente"),
            ("CREAR", "Generar nuevo gasto operacional")
        ],
        widget=forms.RadioSelect(
            attrs={"class": "form-check-input"}
        ),
        initial="VINCULAR"
    )

    gasto = forms.ModelChoiceField(
        label="Gasto financiero existente",
        queryset=GastoOperacional.objects.none(),
        required=False,
        empty_label="Selecciona un gasto",
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    motivo = forms.CharField(
        label="Justificacion del nuevo gasto",
        required=False,
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Describe el origen del gasto..."
            }
        )
    )

    confirmar = forms.BooleanField(
        label="Confirmo que este gasto no ha sido registrado anteriormente.",
        required=False,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        )
    )

    def __init__(self, *args, mantenimiento, **kwargs):

        super().__init__(*args, **kwargs)

        self.mantenimiento = mantenimiento

        self.fields["gasto"].queryset = (
            GastoOperacional.objects
            .filter(
                activo=True,
                categoria__activo=True,
                categoria__nombre__iexact="Mantenimiento",
                origen=mantenimiento.origen,
                monto=mantenimiento.costo_total,
                fecha_devengo__year=mantenimiento.fecha.year,
                fecha_devengo__month=mantenimiento.fecha.month,
                mantenimiento__isnull=True,
                estado__in=["PENDIENTE", "PAGADO"]
            )
            .order_by("-fecha_devengo", "-pk")
        )

    def clean(self):

        datos = super().clean()

        operacion = datos.get("operacion")
        gasto = datos.get("gasto")
        motivo = (datos.get("motivo") or "").strip()
        confirmar = datos.get("confirmar")

        if operacion == "VINCULAR":

            if not gasto:
                self.add_error(
                    "gasto",
                    "Debes seleccionar un gasto existente."
                )

        elif operacion == "CREAR":

            if gasto:
                self.add_error(
                    "gasto",
                    "No selecciones un gasto existente si deseas crear uno nuevo."
                )

            if not motivo:
                self.add_error(
                    "motivo",
                    "Debes justificar el nuevo gasto."
                )

            if not confirmar:
                self.add_error(
                    "confirmar",
                    "Debes confirmar que el gasto no esta duplicado."
                )

        datos["motivo"] = motivo

        return datos


class DesvincularGastoForm(forms.Form):

    gasto_esperado_id = forms.IntegerField(
        min_value=1,
        widget=forms.HiddenInput()
    )

    motivo = forms.CharField(
        label="Motivo de la desvinculacion",
        required=True,
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Explica por que necesitas "
                    "corregir esta asociacion financiera..."
                )
            }
        )
    )

    confirmar = forms.BooleanField(
        label=(
            "Confirmo que deseo desvincular el gasto "
            "sin eliminarlo ni modificar su estado de pago."
        ),
        required=True,
        widget=forms.CheckboxInput(
            attrs={
                "class": "form-check-input"
            }
        )
    )

    def clean_motivo(self):

        motivo = self.cleaned_data["motivo"].strip()

        if not motivo:
            raise forms.ValidationError(
                "Debes indicar el motivo de la desvinculacion."
            )

        return motivo

