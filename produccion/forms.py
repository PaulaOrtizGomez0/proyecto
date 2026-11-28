
# produccion/forms.py

from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import LoteProduccion
from inventario.models import Insumo, Ubicacion
from productos.models import Producto


class LoteProduccionForm(forms.ModelForm):

    class Meta:
        model = LoteProduccion

        fields = [
            "fecha",
            "estanque",
            "litros",
            "observaciones",
        ]

        widgets = {
            "fecha": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                }
            ),

            "estanque": forms.Select(
                attrs={
                    "class": "form-select",
                }
            ),

            "litros": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.01",
                    "min": "0.01",
                }
            ),

            "observaciones": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["fecha"].initial = (
            self.fields["fecha"].initial or timezone.localdate()
        )

        self.fields["estanque"].queryset = (
            self.fields["estanque"].queryset.filter(
                activo=True
            )
        )

    def clean_litros(self):
        litros = self.cleaned_data["litros"]

        if litros <= Decimal("0"):
            raise forms.ValidationError(
                "Los litros deben ser mayores que cero."
            )

        return litros


class ConsumoInsumoForm(forms.Form):

    lote = forms.ModelChoiceField(
        queryset=LoteProduccion.objects.filter(
            estado="EN_PROCESO",
            activo=True,
        ).order_by("-fecha"),

        label="Lote de producción",

        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        )
    )

    insumo = forms.ModelChoiceField(
        queryset=Insumo.objects.filter(
            activo=True,
        ).order_by("nombre"),

        label="Insumo",

        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        )
    )

    ubicacion = forms.ModelChoiceField(
        queryset=Ubicacion.objects.filter(
            activo=True,
        ).order_by("nombre"),

        label="Ubicación de salida",

        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        )
    )

    cantidad = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),

        label="Cantidad consumida",

        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0.01",
            }
        )
    )

    observaciones = forms.CharField(
        required=False,
        max_length=255,

        label="Observaciones",

        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Detalle del consumo",
            }
        )
    )


class DetalleProduccionForm(forms.Form):
    """
    Formulario para registrar las unidades físicas
    envasadas durante un lote de producción.
    """

    producto = forms.ModelChoiceField(
        queryset=Producto.objects.none(),

        label="Producto envasado",

        empty_label="Seleccione un producto",

        widget=forms.Select(
            attrs={
                "class": "form-select",
            }
        )
    )

    cantidad = forms.IntegerField(
        min_value=1,

        label="Cantidad de unidades producidas",

        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "min": "1",
                "step": "1",
                "placeholder": "Ej. 35",
            }
        )
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Se excluyen productos compuestos (packs/promociones).
        # Los productos físicos pueden seguir siendo componentes
        # de una promoción sin quedar excluidos del formulario.
        self.fields["producto"].queryset = (
            Producto.objects
            .filter(
                activo=True,
                componentes__isnull=True,
            )
            .distinct()
            .order_by("nombre")
        )
