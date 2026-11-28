
# inventario/forms.py

from django import forms
from django.core.exceptions import ValidationError

from .models import MovimientoInventario


class MovimientoInventarioForm(forms.ModelForm):

    class Meta:
        model = MovimientoInventario

        fields = [
            "insumo",
            "ubicacion",
            "tipo_movimiento",
            "cantidad",
            "comentario",
        ]

        widgets = {
            "insumo": forms.Select(attrs={
                "class": "form-select",
            }),
            "ubicacion": forms.Select(attrs={
                "class": "form-select",
            }),
            "tipo_movimiento": forms.Select(attrs={
                "class": "form-select",
            }),
            "cantidad": forms.NumberInput(attrs={
                "class": "form-control",
                "step": "0.01",
                "min": "0",
            }),
            "comentario": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Motivo del movimiento",
            }),
        }

    def clean(self):

        cleaned_data = super().clean()

        tipo = cleaned_data.get("tipo_movimiento")
        cantidad = cleaned_data.get("cantidad")

        if cantidad is not None:

            if cantidad < 0:
                raise ValidationError(
                    "La cantidad no puede ser negativa."
                )

            if tipo in ("ENTRADA", "SALIDA") and cantidad <= 0:
                raise ValidationError(
                    "Las entradas y salidas deben ser mayores que cero."
                )

        return cleaned_data
