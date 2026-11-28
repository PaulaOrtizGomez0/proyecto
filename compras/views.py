
from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import render, redirect
from django.views import View
from django.views.generic import ListView, DetailView

from core.mixins import RolRequiredMixin
from inventario.services import obtener_bodega_central

from .models import OrdenCompra
from .forms import (
    OrdenCompraForm,
    DetalleOrdenCompraFormSet,
)
from .services import (
    generar_numero_orden,
    recepcionar_orden,
)


# ==================================================
# 1. LISTADO DE ORDENES DE COMPRA
# ==================================================

class OrdenCompraListView(RolRequiredMixin, ListView):

    model = OrdenCompra
    template_name = "compras/ordencompra_list.html"
    context_object_name = "ordenes"

    roles_permitidos = ["ADMIN", "GERENTE"]

    def get_queryset(self):

        return (
            OrdenCompra.objects
            .select_related("proveedor", "ubicacion")
            .order_by("-fecha", "-created_at")
        )

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["total_pendientes"] = (
            self.get_queryset()
            .filter(estado="PENDIENTE")
            .count()
        )

        ctx["total_recepcionadas"] = (
            self.get_queryset()
            .filter(estado="RECEPCIONADA")
            .count()
        )

        return ctx


# ==================================================
# 2. CREAR ORDEN DE COMPRA
# ==================================================

class OrdenCompraCreateView(RolRequiredMixin, View):

    template_name = "compras/ordencompra_form.html"

    roles_permitidos = ["ADMIN"]

    def get(self, request, *args, **kwargs):

        orden = OrdenCompra()

        form = OrdenCompraForm(instance=orden)

        formset = DetalleOrdenCompraFormSet(
            instance=orden,
            prefix="detalles",
        )

        return render(
            request,
            self.template_name,
            {
                "form": form,
                "formset": formset,
            },
        )

    def post(self, request, *args, **kwargs):

        orden = OrdenCompra()

        form = OrdenCompraForm(
            request.POST,
            instance=orden,
        )

        formset = DetalleOrdenCompraFormSet(
            request.POST,
            instance=orden,
            prefix="detalles",
        )

        if not form.is_valid() or not formset.is_valid():

            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "formset": formset,
                },
                status=400,
            )

        # Obtener obligatoriamente la bodega central.
        try:

            bodega_central = obtener_bodega_central()

        except ValidationError as error:

            form.add_error(None, error)

            return render(
                request,
                self.template_name,
                {
                    "form": form,
                    "formset": formset,
                },
                status=400,
            )

        # Crear orden y detalles en una única transacción.
        with transaction.atomic():

            orden = form.save(commit=False)

            orden.numero = generar_numero_orden()

            orden.ubicacion = bodega_central

            orden.estado = "PENDIENTE"

            orden.total = Decimal("0.00")

            orden.save()

            formset.instance = orden

            formset.save()

            orden.total = orden.calcular_total()

            orden.save(
                update_fields=[
                    "total",
                    "updated_at",
                ]
            )

        messages.success(
            request,
            f"Orden {orden.numero} creada correctamente.",
        )

        return redirect(
            "compras_orden_detalle",
            pk=orden.pk,
        )


# ==================================================
# 3. DETALLE DE ORDEN
# ==================================================

class OrdenCompraDetailView(RolRequiredMixin, DetailView):

    model = OrdenCompra

    template_name = "compras/ordencompra_detail.html"

    context_object_name = "orden"

    roles_permitidos = ["ADMIN", "GERENTE"]

    def get_queryset(self):

        return (
            OrdenCompra.objects
            .select_related(
                "proveedor",
                "ubicacion",
            )
            .prefetch_related("detalles__insumo")
        )


# ==================================================
# 4. RECEPCIONAR ORDEN DE COMPRA
# ==================================================

class OrdenCompraReceiveView(RolRequiredMixin, View):

    roles_permitidos = ["ADMIN"]

    def post(self, request, pk):

        try:

            orden = recepcionar_orden(
                pk,
                usuario=request.user,
            )

            messages.success(
                request,
                (
                    f"Orden {orden.numero} recepcionada correctamente. "
                    "El inventario fue actualizado."
                ),
            )

        except OrdenCompra.DoesNotExist:

            raise Http404(
                "Orden de compra no encontrada."
            )

        except ValidationError as error:

            messages.error(
                request,
                " ".join(error.messages),
            )

        return redirect(
            "compras_orden_detalle",
            pk=pk,
        )
