# inventario/views.py

from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, FormView, TemplateView

from core.mixins import RolRequiredMixin
from productos.models import Producto

from .models import (
    Insumo,
    StockInsumo,
    MovimientoInventario,
    StockProducto,
    MovimientoStockProducto,
)
from .forms import (
    MovimientoInventarioForm,
    MovimientoStockProductoForm,
)
from .services import (
    obtener_bodega_central,
    registrar_movimiento_stock_producto,
)


# ==================================================
# INVENTARIO DE PRODUCTOS TERMINADOS
# ==================================================

class ProductoStockDashboardView(RolRequiredMixin, TemplateView):
    """
    Panel centralizado de existencias de productos terminados.
    No modifica el stock: consulta StockProducto y sus movimientos.
    """

    template_name = "inventario/producto_dashboard.html"
    roles_permitidos = ["ADMIN", "OPERARIO", "GERENTE"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        bodega = None
        error_bodega = ""

        try:
            bodega = obtener_bodega_central()
        except ValidationError as exc:
            error_bodega = "; ".join(exc.messages)

        stock_map = {}
        if bodega:
            stock_map = dict(
                StockProducto.objects.filter(
                    ubicacion=bodega
                ).values_list("producto_id", "cantidad")
            )

        productos = (
            Producto.objects
            .filter(activo=True)
            .select_related("categoria")
            .order_by("nombre")
        )

        productos_stock = [
            {
                "producto": producto,
                "stock_actual": stock_map.get(producto.pk, 0),
            }
            for producto in productos
        ]

        movimientos_recientes = (
            MovimientoStockProducto.objects
            .select_related(
                "producto",
                "ubicacion",
                "usuario",
                "pedido",
            )
            .order_by("-created_at")[:8]
        )

        context.update({
            "bodega_central": bodega,
            "error_bodega": error_bodega,
            "productos_stock": productos_stock,
            "total_productos": len(productos_stock),
            "total_unidades": sum(stock_map.values()),
            "productos_sin_stock": sum(
                1 for item in productos_stock
                if item["stock_actual"] == 0
            ),
            "productos_con_stock": sum(
                1 for item in productos_stock
                if item["stock_actual"] > 0
            ),
            "movimientos_recientes": movimientos_recientes,
        })
        return context


class MovimientoStockProductoListView(RolRequiredMixin, ListView):
    model = MovimientoStockProducto
    template_name = "inventario/producto_movimiento_list.html"
    context_object_name = "movimientos"
    paginate_by = 25
    roles_permitidos = ["ADMIN", "OPERARIO", "GERENTE"]

    def get_queryset(self):
        return (
            MovimientoStockProducto.objects
            .select_related(
                "producto",
                "ubicacion",
                "usuario",
                "pedido",
            )
            .order_by("-created_at")
        )


class MovimientoStockProductoCreateView(RolRequiredMixin, FormView):
    form_class = MovimientoStockProductoForm
    template_name = "inventario/producto_movimiento_form.html"
    success_url = reverse_lazy("inventario_producto_dashboard")
    roles_permitidos = ["ADMIN", "OPERARIO"]

    def form_valid(self, form):
        try:
            movimiento = registrar_movimiento_stock_producto(
                producto=form.cleaned_data["producto"],
                cantidad=form.cleaned_data["cantidad"],
                tipo_movimiento=form.cleaned_data["tipo_movimiento"],
                usuario=self.request.user,
                comentario=form.cleaned_data.get("comentario", ""),
            )
        except ValidationError as exc:
            form.add_error(None, exc)
            return self.form_invalid(form)

        tipo = movimiento.get_tipo_movimiento_display()
        messages.success(
            self.request,
            (
                f"{tipo} registrada correctamente: "
                f"{movimiento.cantidad} unidades de "
                f"{movimiento.producto.nombre}."
            ),
        )
        return redirect(self.success_url)


# ==================================================
# INVENTARIO DE INSUMOS (FUNCIONALIDAD EXISTENTE)
# ==================================================

class InsumoListView(RolRequiredMixin, ListView):
    model = Insumo
    template_name = "inventario/insumo_list.html"
    context_object_name = "insumos"
    roles_permitidos = ["ADMIN", "OPERARIO", "GERENTE"]

    def get_queryset(self):
        return (
            Insumo.objects
            .annotate(
                stock_total=Coalesce(
                    Sum("stocks__cantidad"),
                    Value(Decimal("0.00")),
                    output_field=DecimalField(
                        max_digits=10,
                        decimal_places=2,
                    ),
                )
            )
            .order_by("nombre")
        )


class MovimientoInventarioListView(RolRequiredMixin, ListView):
    model = MovimientoInventario
    template_name = "inventario/movimiento_list.html"
    context_object_name = "movimientos"
    roles_permitidos = ["ADMIN", "OPERARIO", "GERENTE"]

    def get_queryset(self):
        return (
            MovimientoInventario.objects
            .select_related("insumo", "ubicacion")
            .order_by("-created_at")
        )


class MovimientoInventarioCreateView(RolRequiredMixin, CreateView):
    model = MovimientoInventario
    form_class = MovimientoInventarioForm
    template_name = "inventario/movimiento_form.html"
    success_url = reverse_lazy("inventario_movimientos")
    roles_permitidos = ["ADMIN", "OPERARIO"]

    def form_valid(self, form):
        insumo = form.cleaned_data["insumo"]
        ubicacion = form.cleaned_data["ubicacion"]
        tipo = form.cleaned_data["tipo_movimiento"]
        cantidad = form.cleaned_data["cantidad"]

        with transaction.atomic():
            stock = (
                StockInsumo.objects
                .select_for_update()
                .filter(insumo=insumo, ubicacion=ubicacion)
                .first()
            )

            if stock is None and tipo == "SALIDA":
                form.add_error(
                    None,
                    (
                        "No existe stock registrado para este insumo "
                        "en la ubicación seleccionada."
                    ),
                )
                return self.form_invalid(form)

            if stock is None:
                stock = StockInsumo.objects.create(
                    insumo=insumo,
                    ubicacion=ubicacion,
                    cantidad=Decimal("0.00"),
                )
            else:
                stock = (
                    StockInsumo.objects
                    .select_for_update()
                    .get(pk=stock.pk)
                )

            stock_anterior = stock.cantidad

            if tipo == "ENTRADA":
                stock.cantidad += cantidad
            elif tipo == "SALIDA":
                if stock.cantidad < cantidad:
                    form.add_error(
                        "cantidad",
                        f"Stock insuficiente. Disponible: {stock.cantidad}",
                    )
                    return self.form_invalid(form)
                stock.cantidad -= cantidad
            elif tipo == "AJUSTE":
                # El ajuste establece la cantidad física verificada.
                stock.cantidad = cantidad

            stock.save(update_fields=["cantidad", "updated_at"])

            movimiento = form.save(commit=False)
            if tipo == "AJUSTE":
                detalle = (
                    f"Ajuste físico: "
                    f"{stock_anterior:.2f} -> {cantidad:.2f}"
                )
                comentario = movimiento.comentario
                movimiento.comentario = (
                    f"{comentario} | {detalle}" if comentario else detalle
                )[:255]
            movimiento.save()

        messages.success(
            self.request,
            (
                f"Movimiento {tipo} registrado correctamente. "
                f"Stock actualizado: {stock.cantidad} {insumo.unidad}."
            ),
        )
        return redirect(self.success_url)
