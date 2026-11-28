# logistica/views.py

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import ListView, CreateView, DetailView

from core.mixins import RolRequiredMixin
from inventario.services import descontar_stock_por_entrega

from .forms import RutaEntregaForm
from .models import RutaEntrega, RutaPedido


# =====================================================
# CONFIGURACIÓN DE PERMISOS
# =====================================================

ROLES_VISUALIZACION = [
    "ADMIN",
    "GERENTE",
    "OPERARIO",
    "CONDUCTOR",
]

ROLES_GESTION = [
    "ADMIN",
    "OPERARIO",
    "CONDUCTOR",
]


# =====================================================
# LISTADO DE RUTAS
# =====================================================

class RutaEntregaListView(RolRequiredMixin, ListView):
    model = RutaEntrega
    template_name = "logistica/ruta_list.html"
    context_object_name = "rutas"
    roles_permitidos = ROLES_VISUALIZACION

    def get_queryset(self):
        queryset = (
            RutaEntrega.objects
            .select_related("vehiculo", "conductor")
            .order_by("-fecha", "-id")
        )

        usuario = self.request.user

        # El conductor solamente visualiza sus propias rutas.
        if not usuario.is_superuser and usuario.rol == "CONDUCTOR":
            queryset = queryset.filter(conductor=usuario)

        return queryset


# =====================================================
# CREAR RUTA Y ASIGNAR PEDIDOS
# =====================================================

class RutaEntregaCreateView(RolRequiredMixin, CreateView):
    model = RutaEntrega
    form_class = RutaEntregaForm
    template_name = "logistica/ruta_form.html"
    roles_permitidos = ["ADMIN", "OPERARIO"]

    def form_valid(self, form):
        pedidos = list(form.cleaned_data["pedidos"])

        with transaction.atomic():
            from ventas.models import Pedido
            ids = [p.pk for p in pedidos]
            pedidos = list(Pedido.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
            if len(pedidos) != len(ids) or any(p.estado != "PENDIENTE" or p.rutas.exists() for p in pedidos):
                form.add_error("pedidos", "Algún pedido ya no está disponible para asignar.")
                return self.form_invalid(form)
            self.object = form.save(commit=False)
            self.object.estado = "ASIGNADA"
            self.object.save()

            relaciones = [
                RutaPedido(ruta=self.object, pedido=pedido)
                for pedido in pedidos
            ]
            RutaPedido.objects.bulk_create(relaciones)

        messages.success(
            self.request,
            f"Ruta creada correctamente. Se asignaron {len(pedidos)} pedidos."
        )

        return redirect("logistica_ruta_detalle", pk=self.object.pk)

    def form_invalid(self, form):
        messages.error(self.request, "Revisa los datos de la ruta.")
        return super().form_invalid(form)


# =====================================================
# DETALLE DE RUTA
# =====================================================

class RutaEntregaDetailView(RolRequiredMixin, DetailView):
    model = RutaEntrega
    template_name = "logistica/ruta_detalle.html"
    context_object_name = "ruta"
    roles_permitidos = ROLES_VISUALIZACION

    def get_queryset(self):
        queryset = (
            RutaEntrega.objects
            .select_related("vehiculo", "conductor")
            .prefetch_related(
                "ruta_pedidos__pedido__cliente",
                "ruta_pedidos__pedido__sector_entrega",
                "ruta_pedidos__pedido__detalles__producto",
            )
        )

        usuario = self.request.user

        # Restricción de acceso para conductores.
        if not usuario.is_superuser and usuario.rol == "CONDUCTOR":
            queryset = queryset.filter(conductor=usuario)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        usuario = self.request.user

        context["puede_operar"] = (
            usuario.is_superuser or usuario.rol in ROLES_GESTION
        )
        context["total_pedidos"] = self.object.ruta_pedidos.count()
        context["pedidos_entregados"] = (
            self.object.ruta_pedidos
            .filter(pedido__estado="ENTREGADO")
            .count()
        )

        return context


# =====================================================
# ACTUALIZAR ESTADOS DE RUTA Y ENTREGAS
# =====================================================

@login_required
@require_POST
@transaction.atomic
def actualizar_estado_ruta(request, pk):
    ruta = get_object_or_404(
        RutaEntrega.objects.select_for_update(),
        pk=pk,
    )

    usuario = request.user

    # -------------------------------------------------
    # VALIDAR PERMISOS
    # -------------------------------------------------

    if not usuario.is_superuser and usuario.rol not in ROLES_GESTION:
        raise PermissionDenied(
            "No tienes permisos para gestionar rutas."
        )

    if (
        usuario.rol == "CONDUCTOR"
        and ruta.conductor_id != usuario.pk
    ):
        raise PermissionDenied(
            "Esta ruta no está asignada a tu usuario."
        )

    accion = request.POST.get("accion")

    # -------------------------------------------------
    # 1. MARCAR RUTA COMO CARGADA
    # -------------------------------------------------

    if accion == "cargar":
        if ruta.estado != "ASIGNADA":
            messages.warning(
                request,
                "La ruta no se encuentra en estado ASIGNADA.",
            )
        else:
            ruta.estado = "CARGADA"
            ruta.save(update_fields=["estado", "updated_at"])

            messages.success(request, "Ruta marcada como cargada.")

    # -------------------------------------------------
    # 2. INICIAR RECORRIDO
    # -------------------------------------------------

    elif accion == "iniciar":
        if ruta.estado != "CARGADA":
            messages.warning(
                request,
                "Primero debes marcar la ruta como cargada.",
            )
        else:
            ruta.estado = "EN_CAMINO"
            ruta.save(update_fields=["estado", "updated_at"])

            # Cambiar pedidos pendientes a EN_RUTA.
            for relacion in ruta.ruta_pedidos.select_related("pedido"):
                pedido = relacion.pedido

                if pedido.estado == "PENDIENTE":
                    pedido.estado = "EN_RUTA"
                    pedido.save(update_fields=["estado", "updated_at"])

            messages.success(
                request,
                "Recorrido iniciado correctamente.",
            )

    # -------------------------------------------------
    # 3. CONFIRMAR ENTREGA Y DESCONTAR INVENTARIO
    # -------------------------------------------------

    elif accion == "entregar":
        if ruta.estado != "EN_CAMINO":
            messages.warning(
                request,
                "La ruta debe estar EN CAMINO para entregar pedidos.",
            )
        else:
            pedido_id = request.POST.get("pedido_id")

            relacion = get_object_or_404(
                RutaPedido.objects.select_for_update(),
                ruta=ruta,
                pedido_id=pedido_id,
            )
            pedido = relacion.pedido

            if pedido.estado != "EN_RUTA":
                messages.warning(
                    request,
                    "El pedido no se encuentra en ruta.",
                )
            else:
                try:
                    # El servicio valida stock, descompone promociones,
                    # registra movimientos y actualiza el stock central.
                    # Su transacción interna revierte cualquier descuento
                    # parcial si falta stock de algún componente.
                    descontar_stock_por_entrega(
                        pedido=pedido,
                        usuario=usuario,
                    )

                except ValidationError as error:
                    messages.error(
                        request,
                        "No se pudo confirmar la entrega: "
                        + "; ".join(error.messages),
                    )

                else:
                    # El pedido solo se marca entregado si el descuento
                    # de inventario terminó correctamente.
                    pedido.estado = "ENTREGADO"
                    pedido.save(
                        update_fields=["estado", "updated_at"]
                    )

                    relacion.fecha_hora_estado = timezone.now()
                    relacion.save(
                        update_fields=[
                            "fecha_hora_estado",
                            "updated_at",
                        ]
                    )

                    pendientes = (
                        ruta.ruta_pedidos
                        .exclude(pedido__estado="ENTREGADO")
                        .exists()
                    )

                    if not pendientes:
                        ruta.estado = "ENTREGADA"
                        ruta.save(
                            update_fields=["estado", "updated_at"]
                        )

                        messages.success(
                            request,
                            "Todas las entregas fueron completadas. "
                            "Ruta finalizada e inventario actualizado.",
                        )
                    else:
                        messages.success(
                            request,
                            f"Pedido {pedido.numero} entregado. "
                            "Inventario actualizado correctamente.",
                        )

    # -------------------------------------------------
    # ACCIÓN NO RECONOCIDA
    # -------------------------------------------------

    else:
        messages.error(request, "Acción no reconocida.")

    return redirect("logistica_ruta_detalle", pk=ruta.pk)
