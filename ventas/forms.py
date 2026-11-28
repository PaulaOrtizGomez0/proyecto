# ventas/forms.py

import re

from django import forms
from django.core.validators import RegexValidator

from clientes.models import SectorEntrega


class CheckoutPublicoForm(forms.Form):
    """
    Formulario público de checkout.
    No requiere autenticación.
    Los datos se utilizarán para preparar el pedido de WhatsApp.
    """

    nombre = forms.CharField(
        label="Nombre completo",
        max_length=120,
        widget=forms.TextInput(),
    )

    correo = forms.EmailField(
        label="Correo electrónico",
        widget=forms.EmailInput(),
    )

    telefono = forms.CharField(
        label="Teléfono de contacto",
        max_length=20,
        validators=[
            RegexValidator(
                regex=r"^\+?56\s?9\s?\d{4}\s?\d{4}$",
                message=(
                    "Ingrese un número chileno válido. "
                    "Ejemplo: +56 9 1234 5678."
                ),
            )
        ],
        widget=forms.TextInput(),
    )

    sector_entrega = forms.ModelChoiceField(
        queryset=SectorEntrega.objects.filter(
            activo=True
        ).order_by("nombre"),
        empty_label="Seleccione sector",
        label="Sector de entrega",
    )

    direccion = forms.CharField(
        label="Dirección de entrega",
        max_length=200,
        widget=forms.Textarea(),
    )

    rut_numero = forms.CharField(
        label="RUT (sin DV, opcional)",
        required=False,
        max_length=8,
        widget=forms.TextInput(),
        help_text=(
            "Ingrese solo los 7 u 8 dígitos, "
            "sin puntos, guion ni dígito verificador."
        ),
    )

    FORMA_PAGO_CHOICES = [
        ("EFECTIVO", "Efectivo al momento de la entrega"),
        ("TRANSFERENCIA", "Transferencia bancaria"),
    ]

    forma_pago = forms.ChoiceField(
        label="Forma de pago",
        choices=FORMA_PAGO_CHOICES,
        widget=forms.RadioSelect(),
        initial="EFECTIVO",
    )

    comentarios = forms.CharField(
        label="Comentarios adicionales (opcional)",
        required=False,
        widget=forms.Textarea(),
    )

    # =====================================================
    # INICIALIZACIÓN Y ESTILOS
    # =====================================================

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():

            widget = field.widget

            if isinstance(widget, forms.RadioSelect):
                widget.attrs.setdefault(
                    "class",
                    "form-check-input"
                )

            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault(
                    "class",
                    "form-select"
                )

            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault(
                    "class",
                    "form-control"
                )
                widget.attrs.setdefault("rows", 3)

            else:
                widget.attrs.setdefault(
                    "class",
                    "form-control"
                )

        self.fields["nombre"].widget.attrs.update({
            "placeholder": "Ej: Juan Pérez",
            "autocomplete": "name",
        })

        self.fields["correo"].widget.attrs.update({
            "placeholder": "Ej: nombre@correo.cl",
            "autocomplete": "email",
        })

        self.fields["telefono"].widget.attrs.update({
            "placeholder": "+56 9 1234 5678",
            "inputmode": "tel",
            "autocomplete": "tel",
        })

        self.fields["direccion"].widget.attrs.update({
            "placeholder": "Calle, número, departamento y ciudad",
            "autocomplete": "street-address",
        })

        self.fields["rut_numero"].widget.attrs.update({
            "placeholder": "Ej: 12345678",
            "inputmode": "numeric",
        })

        self.fields["comentarios"].widget.attrs.update({
            "placeholder": (
                "Instrucciones especiales de entrega "
                "(opcional)"
            ),
        })

    # =====================================================
    # VALIDACIONES
    # =====================================================

    def clean_nombre(self):
        nombre = self.cleaned_data["nombre"].strip()

        if len(nombre) < 3:
            raise forms.ValidationError(
                "Ingrese un nombre válido."
            )

        return nombre

    def clean_correo(self):
        return self.cleaned_data["correo"].strip().lower()

    def clean_telefono(self):
        telefono = self.cleaned_data["telefono"].strip()

        digitos = re.sub(r"\D", "", telefono)

        if len(digitos) == 9 and digitos.startswith("9"):
            return "+56" + digitos

        if (
            len(digitos) == 11
            and digitos.startswith("569")
        ):
            return "+" + digitos

        raise forms.ValidationError(
            "El teléfono debe corresponder a un móvil chileno."
        )

    def clean_direccion(self):
        direccion = self.cleaned_data["direccion"].strip()

        if len(direccion) < 5:
            raise forms.ValidationError(
                "Ingrese una dirección de entrega válida."
            )

        return direccion

    def clean_rut_numero(self):
        data = (
            self.cleaned_data.get("rut_numero") or ""
        ).strip()

        if not data:
            return ""

        # Permitir espacios y puntos de formato,
        # pero no un dígito verificador adicional.
        rut_numero = re.sub(r"[.\s]", "", data)

        if (
            not rut_numero.isdigit()
            or len(rut_numero) not in (7, 8)
        ):
            raise forms.ValidationError(
                "El RUT debe contener 7 u 8 dígitos numéricos, "
                "sin dígito verificador."
            )

        return rut_numero

    def clean_comentarios(self):
        return (
            self.cleaned_data.get("comentarios") or ""
        ).strip()


from clientes.models import Cliente
from productos.models import Producto
from .models import Pedido
from django.forms import formset_factory

class PedidoInternoForm(forms.Form):
    cliente = forms.ModelChoiceField(queryset=Cliente.objects.filter(activo=True).order_by("nombre"), widget=forms.Select(attrs={"class":"form-select"}))
    forma_pago = forms.ChoiceField(choices=Pedido.FORMA_PAGO_CHOICES, widget=forms.Select(attrs={"class":"form-select"}))
    comentarios = forms.CharField(required=False, widget=forms.Textarea(attrs={"class":"form-control", "rows":3}))
    token = forms.CharField(widget=forms.HiddenInput, max_length=32)

class LineaPedidoForm(forms.Form):
    producto = forms.ModelChoiceField(queryset=Producto.objects.filter(activo=True).order_by("nombre"), widget=forms.Select(attrs={"class":"form-select"}))
    cantidad = forms.IntegerField(min_value=1, max_value=100000, widget=forms.NumberInput(attrs={"class":"form-control"}))

LineasPedidoFormSet = formset_factory(LineaPedidoForm, extra=5, min_num=1, validate_min=True, max_num=20, validate_max=True)
