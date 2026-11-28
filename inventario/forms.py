from django import forms
from django.core.exceptions import ValidationError

from productos.models import Producto
from .models import MovimientoInventario, MovimientoStockProducto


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
            "insumo": forms.Select(attrs={"class": "form-select"}),
            "ubicacion": forms.Select(attrs={"class": "form-select"}),
            "tipo_movimiento": forms.Select(attrs={"class": "form-select"}),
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
                raise ValidationError("La cantidad no puede ser negativa.")
            if tipo in ("ENTRADA", "SALIDA") and cantidad <= 0:
                raise ValidationError("La cantidad debe ser mayor que cero.")

        return cleaned_data


class MovimientoStockProductoForm(forms.Form):
    producto = forms.ModelChoiceField(
        queryset=Producto.objects.none(),
        label="Producto",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    tipo_movimiento = forms.ChoiceField(
        choices=MovimientoStockProducto.TIPO_CHOICES,
        label="Tipo de movimiento",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    cantidad = forms.IntegerField(
        min_value=1,
        label="Cantidad de unidades",
        widget=forms.NumberInput(attrs={
            "class": "form-control",
            "min": "1",
            "step": "1",
        }),
    )
    comentario = forms.CharField(
        required=False,
        max_length=255,
        label="Observación o motivo",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Ej.: recepción de producción, merma, corrección...",
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["producto"].queryset = (
            Producto.objects.filter(activo=True).order_by("nombre")
        )

    def clean_comentario(self):
        return (self.cleaned_data.get("comentario") or "").strip()
