
from django import forms
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet, inlineformset_factory

from inventario.models import Insumo
from proveedores.models import Proveedor

from .models import OrdenCompra, DetalleOrdenCompra


class OrdenCompraForm(forms.ModelForm):

    class Meta:
        model = OrdenCompra
        fields = ["proveedor", "fecha"]

        widgets = {
            "proveedor": forms.Select(
                attrs={"class": "form-select"}
            ),
            "fecha": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
        }

        labels = {
            "proveedor": "Proveedor",
            "fecha": "Fecha de emisión",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["proveedor"].queryset = (
            Proveedor.objects
            .filter(activo=True)
            .order_by("nombre")
        )


class DetalleOrdenCompraForm(forms.ModelForm):

    class Meta:
        model = DetalleOrdenCompra

        fields = [
            "insumo",
            "cantidad",
            "costo_unitario",
        ]

        widgets = {
            "insumo": forms.Select(
                attrs={"class": "form-select"}
            ),
            "cantidad": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.01",
                    "min": "0.01",
                }
            ),
            "costo_unitario": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "step": "0.01",
                    "min": "0",
                }
            ),
        }

        labels = {
            "insumo": "Insumo",
            "cantidad": "Cantidad",
            "costo_unitario": "Costo unitario",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["insumo"].queryset = (
            Insumo.objects
            .filter(activo=True)
            .order_by("nombre")
        )

    def clean_cantidad(self):
        cantidad = self.cleaned_data["cantidad"]

        if cantidad <= 0:
            raise ValidationError(
                "La cantidad debe ser mayor que cero."
            )

        return cantidad

    def clean_costo_unitario(self):
        costo = self.cleaned_data["costo_unitario"]

        if costo < 0:
            raise ValidationError(
                "El costo no puede ser negativo."
            )

        return costo


class BaseDetalleOrdenCompraFormSet(BaseInlineFormSet):

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        insumos = set()

        for form in self.forms:

            datos = form.cleaned_data

            if not datos:
                continue

            if datos.get("DELETE", False):
                continue

            insumo = datos.get("insumo")

            if insumo is None:
                continue

            if insumo.pk in insumos:
                raise ValidationError(
                    "No puedes agregar el mismo insumo "
                    "dos veces en una orden de compra."
                )

            insumos.add(insumo.pk)


DetalleOrdenCompraFormSet = inlineformset_factory(
    OrdenCompra,
    DetalleOrdenCompra,
    form=DetalleOrdenCompraForm,
    formset=BaseDetalleOrdenCompraFormSet,
    fields=[
        "insumo",
        "cantidad",
        "costo_unitario",
    ],
    extra=1,
    min_num=1,
    validate_min=True,
    can_delete=False,
)
