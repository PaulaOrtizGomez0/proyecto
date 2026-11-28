from django import forms
from .models import Cliente
from core.utils import rut as rut_utils


class ClienteForm(forms.ModelForm):
    rut_numero = forms.CharField(
        max_length=8, label="RUT (sin DV)",
        help_text="Ingrese 7 u 8 dígitos, sin puntos ni guion."
    )

    class Meta:
        model = Cliente
        fields = ["rut_numero", "nombre", "direccion", "email", "telefono", "sector_entrega", "activo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.rut:
            self.fields["rut_numero"].initial = self.instance.rut
        for field in self.fields.values():
            widget = field.widget
            widget.attrs["class"] = (
                "form-check-input" if isinstance(widget, forms.CheckboxInput)
                else "form-select" if isinstance(widget, forms.Select)
                else "form-control"
            )

    def clean_rut_numero(self):
        numero = self.cleaned_data["rut_numero"].strip()
        if not numero.isascii() or not numero.isdigit() or len(numero) not in (7, 8):
            raise forms.ValidationError("El RUT debe tener 7 u 8 dígitos, sin DV.")
        dv = rut_utils.calcular_dv(numero)
        existentes = Cliente.objects.filter(rut=numero, dv=dv)
        if self.instance.pk:
            existentes = existentes.exclude(pk=self.instance.pk)
        if existentes.exists():
            raise forms.ValidationError("Ya existe un cliente con este RUT.")
        self.instance.rut = numero
        self.instance.dv = dv
        return numero
