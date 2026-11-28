
# logistica/forms.py

from django import forms
from django.contrib.auth import get_user_model

from .models import RutaEntrega, RutaPedido, Vehiculo
from ventas.models import Pedido

User = get_user_model()


class PedidoChoiceField(forms.ModelMultipleChoiceField):

    def label_from_instance(self, obj):
        return (
            f"{obj.numero} | "
            f"{obj.cliente.nombre} | "
            f"${obj.total:,.0f}"
        )


class RutaEntregaForm(forms.ModelForm):

    fecha = forms.DateField(
        label="Fecha de despacho",
        widget=forms.DateInput(attrs={
            "type": "date",
            "class": "form-control",
        })
    )

    vehiculo = forms.ModelChoiceField(
        queryset=Vehiculo.objects.none(),
        label="Vehículo",
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    conductor = forms.ModelChoiceField(
        queryset=User.objects.none(),
        label="Conductor asignado",
        widget=forms.Select(attrs={
            "class": "form-select",
        })
    )

    pedidos = PedidoChoiceField(
        queryset=Pedido.objects.none(),
        label="Pedidos pendientes",
        required=True,
        widget=forms.SelectMultiple(attrs={
            "class": "form-select",
            "size": "10",
        }),
        help_text=(
            "Puedes seleccionar varios pedidos "
            "manteniendo presionada la tecla Ctrl."
        )
    )

    class Meta:
        model = RutaEntrega
        fields = [
            "fecha",
            "vehiculo",
            "conductor",
        ]

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.fields["vehiculo"].queryset = (
            Vehiculo.objects.all().order_by("patente")
        )

        self.fields["conductor"].queryset = (
            User.objects.filter(
                rol="CONDUCTOR",
                is_active=True
            ).order_by("first_name", "username")
        )

        pedidos_asignados = (
            RutaPedido.objects
            .values_list("pedido_id", flat=True)
        )

        self.fields["pedidos"].queryset = (
            Pedido.objects
            .filter(estado="PENDIENTE")
            .exclude(id__in=pedidos_asignados)
            .select_related("cliente", "sector_entrega")
            .order_by("-fecha", "-id")
        )
