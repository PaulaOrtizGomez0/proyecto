# cuentas/views.py
from decimal import Decimal
from django.db.models import Sum, Count, Q
from clientes.models import Cliente
from planta.models import InventarioBidones
from sensores.models import Alerta, Sensor
from ventas.models import Pedido
from logistica.models import RutaEntrega
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.db import models
from django.db.models import Count, Q
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import (
    CreateView,
    DeleteView,
    ListView,
    TemplateView,
    UpdateView,
)

from produccion.models import LoteProduccion, DetalleProduccion
from inventario.models import StockProducto
from inventario.services import obtener_bodega_central
from ventas.services import cantidades_comprometidas
from django.core.exceptions import ValidationError
from django.db.models import F, DecimalField, ExpressionWrapper
from logistica.models import RutaEntrega, RutaPedido

from .forms import (
    PerfilUsuarioForm,
    UsuarioChangeForm,
    UsuarioCreationForm,
)
from .mixins import RolRequiredMixin
from .models import Usuario


# ===============================================================
# AUTENTICACION
# ===============================================================

class CustomLoginView(LoginView):

    template_name = "registration/login.html"

    def get_success_url(self):

        user = self.request.user

        if user.is_superuser:
            return reverse_lazy("panel_admin")

        destinos = {
            Usuario.Rol.ADMIN: "panel_admin",
            Usuario.Rol.GERENTE: "panel_gerente",
            Usuario.Rol.OPERARIO: "panel_operario",
            Usuario.Rol.CONDUCTOR: "panel_conductor",
        }

        return reverse_lazy(
            destinos.get(user.rol, "panel_operario")
        )


class CustomLogoutView(LogoutView):

    next_page = reverse_lazy("home")


# ===============================================================
# PERFIL DEL USUARIO
# ===============================================================

class PerfilView(LoginRequiredMixin, UpdateView):

    model = Usuario
    form_class = PerfilUsuarioForm
    template_name = "cuentas/perfil.html"
    success_url = reverse_lazy("perfil")

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):

        messages.success(
            self.request,
            "Perfil actualizado correctamente.",
        )

        return super().form_valid(form)


# ===============================================================
# ADMINISTRACION DE USUARIOS: SOLO ADMIN
# ===============================================================

class UsuarioListView(RolRequiredMixin, ListView):

    model = Usuario
    template_name = "cuentas/usuarios_list.html"
    context_object_name = "usuarios"
    rol_requerido = Usuario.Rol.ADMIN


class UsuarioCreateView(RolRequiredMixin, CreateView):

    model = Usuario
    form_class = UsuarioCreationForm
    template_name = "cuentas/usuario_form.html"
    success_url = reverse_lazy("usuarios_list")
    rol_requerido = Usuario.Rol.ADMIN

    def form_valid(self, form):

        messages.success(
            self.request,
            "Usuario creado correctamente.",
        )

        return super().form_valid(form)


class UsuarioUpdateView(RolRequiredMixin, UpdateView):

    model = Usuario
    form_class = UsuarioChangeForm
    template_name = "cuentas/usuario_form.html"
    success_url = reverse_lazy("usuarios_list")
    rol_requerido = Usuario.Rol.ADMIN

    def form_valid(self, form):

        messages.success(
            self.request,
            "Usuario actualizado correctamente.",
        )

        return super().form_valid(form)


class UsuarioDeleteView(RolRequiredMixin, DeleteView):

    model = Usuario
    template_name = "cuentas/usuario_confirm_delete.html"
    success_url = reverse_lazy("usuarios_list")
    rol_requerido = Usuario.Rol.ADMIN

    def delete(self, request, *args, **kwargs):

        messages.success(
            self.request,
            "Usuario eliminado correctamente.",
        )

        return super().delete(request, *args, **kwargs)


# ===============================================================
# PANEL ADMINISTRADOR
# ===============================================================

class PanelAdminView(RolRequiredMixin, TemplateView):

    template_name = "cuentas/panel_admin.html"
    rol_requerido = Usuario.Rol.ADMIN

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        try:
            from clientes.models import Cliente

            ctx["total_clientes"] = Cliente.objects.count()

        except Exception:
            ctx["total_clientes"] = 0

        ctx["total_usuarios"] = Usuario.objects.count()

        try:
            from sensores.models import Sensor

            ctx["sensores_activos"] = Sensor.objects.filter(
                activo=True
            ).count()

            ctx["total_sensores"] = Sensor.objects.count()

        except Exception:
            ctx["sensores_activos"] = 0
            ctx["total_sensores"] = 0


        try:
            from sensores.models import Alerta

            alertas = Alerta.objects.filter(
                atendida=False,
                sensor__activo=True,
            )

            ctx["alertas_abiertas"] = alertas.count()

            ctx["ultimas_alertas"] = alertas.order_by(
                "-created_at"
            )[:5]

        except Exception:
            ctx["alertas_abiertas"] = 0
            ctx["ultimas_alertas"] = []

        try:
            from sensores.models import LecturaSensor

            ctx["lecturas_recientes"] = (
                LecturaSensor.objects
                .select_related("sensor")
                .order_by("-fecha_hora")[:5]
            )

        except Exception:
            ctx["lecturas_recientes"] = []

        ctx["hoy"] = timezone.localdate()

        return ctx


# ===============================================================
# PANEL OPERARIO
# ===============================================================




# ===============================================================
# PANEL OPERARIO
# ===============================================================

def litros_envasados(lotes):
    volumen = ExpressionWrapper(
        F("cantidad") * F("producto__presentacion_litros"),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )
    return DetalleProduccion.objects.filter(lote__in=lotes).aggregate(
        total=Sum(volumen)
    )["total"] or Decimal("0")


def resumen_stock_comercial():
    bodega = obtener_bodega_central()
    comprometidos = cantidades_comprometidas()
    resultado = {"fisico": 0, "comprometido": 0, "disponible": 0,
                 "stock_10": 0, "stock_20": 0}
    from productos.models import Producto
    productos = Producto.objects.filter(activo=True, componentes__isnull=True,
        presentacion_litros__in=[10, 20]).distinct()
    saldos = dict(StockProducto.objects.filter(ubicacion=bodega,
        producto__in=productos).values_list("producto_id", "cantidad"))
    for producto in productos:
        fisico = saldos.get(producto.pk, 0)
        reservado = comprometidos.get(producto.pk, 0)
        disponible = max(0, fisico - reservado)
        resultado["fisico"] += fisico
        resultado["comprometido"] += reservado
        resultado["disponible"] += disponible
        resultado[f"stock_{int(producto.presentacion_litros)}"] += disponible
    return resultado


class PanelOperarioView(RolRequiredMixin, TemplateView):
    template_name = "cuentas/panel_operario.html"
    rol_requerido = Usuario.Rol.OPERARIO

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        hoy = timezone.localdate()

        # Producción finalizada durante el día
        produccion_hoy = LoteProduccion.objects.filter(
            fecha=hoy,
            estado="FINALIZADO"
        )

        ctx["litros_hoy"] = litros_envasados(produccion_hoy)

        ctx["lotes_hoy"] = produccion_hoy.count()

        # Stock comercial: misma bodega y compromisos que el checkout.
        try:
            stock = resumen_stock_comercial()
        except ValidationError as exc:
            ctx["stock_error"] = "; ".join(exc.messages)
        else:
            ctx.update(stock)
            ctx["bidones_preparados"] = stock["disponible"]

        # Conteo IR exclusivamente auxiliar.
        inventario = InventarioBidones.objects.filter(activo=True).order_by("-updated_at").first()
        ctx["ir_10"] = inventario.stock_10 if inventario else None
        ctx["ir_20"] = inventario.stock_20 if inventario else None

        # Alertas pendientes de atención
        alertas = Alerta.objects.filter(
            atendida=False,
            sensor__activo=True
        )

        ctx["alertas_activas"] = alertas.count()

        ctx["ultimas_alertas"] = (
            alertas
            .select_related("sensor")
            .order_by("-created_at")[:5]
        )

        # Sensores activos
        ctx["sensores_activos"] = Sensor.objects.filter(
            activo=True
        ).count()

        ctx["hoy"] = hoy

        return ctx


# ===============================================================
# PANEL GERENTE
# ===============================================================

class PanelGerenteView(RolRequiredMixin, TemplateView):
    template_name = "cuentas/panel_gerente.html"
    rol_requerido = Usuario.Rol.GERENTE

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        hoy = timezone.localdate()

        # -------------------------------------------------------
        # VENTAS DEL MES: únicamente pedidos entregados
        # -------------------------------------------------------

        ventas_mes = Pedido.objects.filter(
            fecha__year=hoy.year,
            fecha__month=hoy.month,
            estado="ENTREGADO"
        )

        total_ventas = (
            ventas_mes.aggregate(
                total=Sum("total")
            )["total"] or Decimal("0")
        )

        ctx["ventas_mes"] = (
            f"${total_ventas:,.0f}".replace(",", ".")
        )

        ctx["pedidos_entregados_mes"] = ventas_mes.count()

        # Pedidos pendientes de entrega
        ctx["pedidos_pendientes"] = Pedido.objects.filter(
            estado__in=["PENDIENTE", "EN_RUTA"]
        ).count()

        # -------------------------------------------------------
        # CLIENTES ACTIVOS
        # -------------------------------------------------------

        ctx["clientes_activos"] = Cliente.objects.filter(
            activo=True
        ).count()

        # -------------------------------------------------------
        # PRODUCCIÓN DEL MES: lotes finalizados
        # -------------------------------------------------------

        produccion_mes = LoteProduccion.objects.filter(
            fecha__year=hoy.year,
            fecha__month=hoy.month,
            estado="FINALIZADO"
        )

        ctx["produccion_mes"] = litros_envasados(produccion_mes)

        ctx["lotes_finalizados_mes"] = produccion_mes.count()

        # -------------------------------------------------------
        # ALERTAS CRÍTICAS PENDIENTES
        # -------------------------------------------------------

        alertas_abiertas = Alerta.objects.filter(
            atendida=False,
            sensor__activo=True
        )

        ctx["alertas_criticas"] = alertas_abiertas.filter(
            severidad="CRITICA"
        ).count()

        ctx["alertas_abiertas"] = alertas_abiertas.count()

        ctx["ultimas_alertas"] = (
            alertas_abiertas
            .select_related("sensor")
            .order_by("-created_at")[:5]
        )

        ctx["hoy"] = hoy

        return ctx


# ===============================================================
# PANEL CONDUCTOR
# ===============================================================

class PanelConductorView(RolRequiredMixin, TemplateView):
    template_name = "cuentas/panel_conductor.html"
    rol_requerido = Usuario.Rol.CONDUCTOR

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        # Cada conductor consulta exclusivamente sus rutas
        rutas_queryset = (
            RutaEntrega.objects
            .filter(conductor=self.request.user)
            .select_related("vehiculo", "conductor")
            .prefetch_related(
                "ruta_pedidos__pedido__cliente",
                "ruta_pedidos__pedido__sector_entrega",
                "ruta_pedidos__pedido__detalles__producto"
            )
            .annotate(
                total_pedidos=Count(
                    "ruta_pedidos",
                    distinct=True
                ),
                pedidos_entregados=Count(
                    "ruta_pedidos",
                    filter=Q(
                        ruta_pedidos__pedido__estado="ENTREGADO"
                    ),
                    distinct=True
                )
            )
            .order_by("-fecha", "-id")
        )

        rutas = list(rutas_queryset)

        ctx["rutas"] = rutas
        ctx["total_rutas"] = len(rutas)

        ctx["pedidos_asignados"] = sum(
            ruta.total_pedidos for ruta in rutas
        )

        ctx["pedidos_entregados"] = sum(
            ruta.pedidos_entregados for ruta in rutas
        )

        ctx["pedidos_pendientes"] = (
            ctx["pedidos_asignados"]
            - ctx["pedidos_entregados"]
        )

        ctx["hoy"] = timezone.localdate()

        return ctx



# ===============================================================
# PANEL GERENTE
# ===============================================================



# ===============================================================
# REDIRECCION AUTOMATICA SEGUN ROL
# ===============================================================

@login_required
def redirigir_por_rol(request):

    user = request.user

    if user.is_superuser:
        return redirect("panel_admin")

    destinos = {
        Usuario.Rol.ADMIN: "panel_admin",
        Usuario.Rol.GERENTE: "panel_gerente",
        Usuario.Rol.OPERARIO: "panel_operario",
        Usuario.Rol.CONDUCTOR: "panel_conductor",
    }

    return redirect(
        destinos.get(user.rol, "panel_operario")
    )
