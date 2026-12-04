


from django import forms


class FiltroFinancieroForm(forms.Form):

    desde = forms.DateField(
        label="Fecha inicial",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    hasta = forms.DateField(
        label="Fecha final",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    origen = forms.ChoiceField(
        label="Origen de los datos",
        choices=[
            ("REAL", "Datos reales"),
            ("SIMULADO", "Simulacion")
        ],
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    def clean(self):

        datos = super().clean()

        desde = datos.get("desde")
        hasta = datos.get("hasta")

        if desde and hasta and desde > hasta:

            self.add_error(
                "hasta",
                "La fecha final debe ser igual o posterior a la inicial."
            )

        return datos




from django.utils import timezone
from .models import CategoriaGasto


class RegistroGastoForm(forms.Form):

    categoria = forms.ModelChoiceField(
        label="Categoria del gasto",
        queryset=CategoriaGasto.objects.filter(
            activo=True
        ).order_by("nombre"),
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    concepto = forms.CharField(
        label="Concepto del gasto",
        max_length=200,
        widget=forms.TextInput(
            attrs={"class": "form-control"}
        )
    )

    monto = forms.DecimalField(
        label="Monto CLP",
        max_digits=14,
        decimal_places=0,
        min_value=1,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": 1,
                "step": 1
            }
        )
    )

    fecha_devengo = forms.DateField(
        label="Fecha del gasto",
        initial=timezone.localdate,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={
                "type": "date",
                "class": "form-control"
            }
        )
    )

    origen = forms.ChoiceField(
        label="Origen",
        choices=[
            ("REAL", "Real"),
            ("SIMULADO", "Simulado")
        ],
        widget=forms.Select(
            attrs={"class": "form-select"}
        )
    )

    descripcion = forms.CharField(
        label="Descripcion",
        required=False,
        max_length=2000,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3
            }
        )
    )

    comprobante = forms.CharField(
        label="Referencia del comprobante",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": "form-control"}
        )
    )

    confirmar = forms.BooleanField(
        label=(
            "Confirmo que este gasto no se encuentra "
            "registrado anteriormente."
        ),
        required=True,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input"}
        )
    )

    def clean_fecha_devengo(self):

        fecha = self.cleaned_data["fecha_devengo"]

        if fecha > timezone.localdate():
            raise forms.ValidationError(
                "No se permiten gastos con fechas futuras."
            )

        return fecha

