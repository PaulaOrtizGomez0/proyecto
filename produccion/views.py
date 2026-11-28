from datetime import date
from decimal import Decimal

# produccion/views.py

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View

from django.views.generic import (
    TemplateView,
    ListView,
    DetailView,
    CreateView,
    FormView,
)

from core.mixins import RolRequiredMixin

from .models import (
    LoteProduccion,
    ConsumoInsumoProduccion,
    DetalleProduccion,
)

from .forms import (
    LoteProduccionForm,
    ConsumoInsumoForm,
    DetalleProduccionForm,
)

from .services import (
    registrar_consumo,
    registrar_detalle_produccion,
    finalizar_lote,
)


ROLES_LECTURA_PRODUCCION = [
    "ADMIN",
    "GERENTE",
    "OPERARIO",
]

ROLES_OPERACION_PRODUCCION = [
    "ADMIN",
    "OPERARIO",
]


# =====================================================
# 1. PLANIFICACIÓN DIARIA
# =====================================================

class PlanProduccionDiariaView(
    RolRequiredMixin,
    TemplateView
):

    template_name = "produccion/plan_produccion_diaria.html"

    roles_permitidos = ROLES_LECTURA_PRODUCCION

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        hoy = timezone.localdate()
        fecha_consulta = hoy
        fecha_error = None
        fecha_texto = self.request.GET.get("fecha")
        if fecha_texto:
            try:
                fecha_consulta = date.fromisoformat(fecha_texto)
            except ValueError:
                fecha_error = "Fecha inválida. Se muestra la fecha actual."

        lotes = list(LoteProduccion.objects.filter(
            fecha=fecha_consulta
        ).select_related("estanque").order_by("id"))
        resumen = {lote.pk: {"unidades": 0, "litros": Decimal("0")} for lote in lotes}
        formatos = {}
        detalles = DetalleProduccion.objects.filter(
            lote_id__in=resumen.keys(), activo=True, lote__estado="FINALIZADO"
        ).select_related("producto")
        for detalle in detalles:
            litros = detalle.cantidad * detalle.producto.presentacion_litros
            resumen[detalle.lote_id]["unidades"] += detalle.cantidad
            resumen[detalle.lote_id]["litros"] += litros
            formato = formatos.setdefault(detalle.producto_id, {
                "nombre": detalle.producto.nombre,
                "formato": detalle.producto.presentacion_litros,
                "unidades": 0, "litros": Decimal("0"),
            })
            formato["unidades"] += detalle.cantidad
            formato["litros"] += litros
        for lote in lotes:
            lote.unidades_envasadas = resumen[lote.pk]["unidades"]
            lote.litros_envasados = resumen[lote.pk]["litros"]
        programados = sum((l.litros for l in lotes), Decimal("0"))
        envasados = sum((l.litros_envasados for l in lotes), Decimal("0"))
        ctx.update({
            "hoy": hoy, "fecha_consulta": fecha_consulta, "fecha_error": fecha_error,
            "lotes_hoy": lotes, "total_litros_hoy": programados,
            "total_lotes_hoy": len(lotes),
            "lotes_en_proceso_hoy": sum(l.estado == "EN_PROCESO" for l in lotes),
            "lotes_finalizados_hoy": sum(l.estado == "FINALIZADO" for l in lotes),
            "lotes_pendientes": sum(l.estado == "PENDIENTE" for l in lotes),
            "litros_envasados": envasados,
            "unidades_envasadas": sum(l.unidades_envasadas for l in lotes),
            "cumplimiento": envasados * 100 / programados if programados > 0 else None,
            "formatos": sorted(formatos.values(), key=lambda f: f["nombre"]),
        })

        return ctx


# =====================================================
# 2. LISTADO DE ÓRDENES DE PRODUCCIÓN
# =====================================================

class OrdenesProduccionListView(
    RolRequiredMixin,
    ListView
):

    model = LoteProduccion

    template_name = (
        "produccion/ordenes_produccion_list.html"
    )

    context_object_name = "lotes"

    paginate_by = 20

    roles_permitidos = ROLES_LECTURA_PRODUCCION

    def get_queryset(self):

        return (
            LoteProduccion.objects
            .select_related("estanque")
            .order_by("-fecha", "-id")
        )


# =====================================================
# 3. DETALLE DEL LOTE
# =====================================================

class OrdenProduccionDetalleView(
    RolRequiredMixin,
    DetailView
):

    model = LoteProduccion

    template_name = (
        "produccion/orden_produccion_detalle.html"
    )

    context_object_name = "lote"

    roles_permitidos = ROLES_LECTURA_PRODUCCION

    def get_queryset(self):

        return (
            LoteProduccion.objects
            .select_related("estanque")
            .prefetch_related(
                "consumos__insumo",
                "consumos__ubicacion",
                "detalles_productos__producto",
                "movimientos_stock__producto",
            )
        )

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["form_producto"] = DetalleProduccionForm()

        ctx["productos_envasados"] = (
            self.object.detalles_productos
            .filter(activo=True)
            .select_related("producto")
        )

        ctx["movimientos_produccion"] = (
            self.object.movimientos_stock
            .select_related(
                "producto",
                "ubicacion",
                "usuario",
            )
            .order_by("-created_at")
        )

        return ctx


# =====================================================
# 4. CREAR LOTE DE PRODUCCIÓN
# =====================================================

class LoteProduccionCreateView(
    RolRequiredMixin,
    CreateView
):

    model = LoteProduccion

    form_class = LoteProduccionForm

    template_name = "produccion/lote_form.html"

    success_url = reverse_lazy(
        "ordenes_produccion_list"
    )

    roles_permitidos = ROLES_OPERACION_PRODUCCION

    def form_valid(self, form):

        messages.success(
            self.request,
            "Lote de producción creado correctamente."
        )

        return super().form_valid(form)


# =====================================================
# 5. CAMBIO DE ESTADO DEL LOTE
# =====================================================

class CambiarEstadoLoteView(
    RolRequiredMixin,
    View
):

    roles_permitidos = ROLES_OPERACION_PRODUCCION

    estado_origen = None

    estado_destino = None

    campo_hora = None

    mensaje = None

    def post(self, request, pk):

        with transaction.atomic():

            lote = get_object_or_404(
                LoteProduccion.objects.select_for_update(),
                pk=pk
            )

            if lote.estado != self.estado_origen:

                messages.error(
                    request,
                    "No se puede realizar esta operación "
                    "desde el estado actual del lote."
                )

                return redirect(
                    "orden_produccion_detalle",
                    pk=lote.pk
                )

            lote.estado = self.estado_destino

            setattr(
                lote,
                self.campo_hora,
                timezone.localtime()
                .time()
                .replace(microsecond=0)
            )

            lote.save(
                update_fields=[
                    "estado",
                    self.campo_hora,
                    "updated_at",
                ]
            )

        messages.success(
            request,
            self.mensaje
        )

        return redirect(
            "orden_produccion_detalle",
            pk=lote.pk
        )


# =====================================================
# 6. INICIAR LOTE
# =====================================================

class IniciarLoteView(CambiarEstadoLoteView):

    estado_origen = "PENDIENTE"

    estado_destino = "EN_PROCESO"

    campo_hora = "hora_inicio"

    mensaje = "Producción iniciada correctamente."


# =====================================================
# 7. REGISTRAR PRODUCTOS ENVASADOS
# =====================================================

class RegistrarDetalleProduccionView(
    RolRequiredMixin,
    View
):

    roles_permitidos = ROLES_OPERACION_PRODUCCION

    def post(self, request, pk):

        lote = get_object_or_404(
            LoteProduccion,
            pk=pk
        )

        form = DetalleProduccionForm(request.POST)

        if not form.is_valid():

            for errores in form.errors.values():

                for error in errores:

                    messages.error(
                        request,
                        error
                    )

            return redirect(
                "orden_produccion_detalle",
                pk=lote.pk
            )

        try:

            detalle = registrar_detalle_produccion(
                lote=lote,

                producto=form.cleaned_data["producto"],

                cantidad=form.cleaned_data["cantidad"],
            )

        except ValidationError as error:

            for mensaje in error.messages:

                messages.error(
                    request,
                    mensaje
                )

            return redirect(
                "orden_produccion_detalle",
                pk=lote.pk
            )

        messages.success(
            request,
            (
                f"Producción registrada correctamente: "
                f"{detalle.cantidad} unidades de "
                f"{detalle.producto.nombre}."
            )
        )

        return redirect(
            "orden_produccion_detalle",
            pk=lote.pk
        )


# =====================================================
# 8. FINALIZAR LOTE E INGRESAR PRODUCTOS AL INVENTARIO
# =====================================================

class FinalizarLoteView(
    RolRequiredMixin,
    View
):

    roles_permitidos = ROLES_OPERACION_PRODUCCION

    def post(self, request, pk):

        lote = get_object_or_404(
            LoteProduccion,
            pk=pk
        )

        try:

            movimientos = finalizar_lote(
                lote=lote,
                usuario=request.user,
            )

        except ValidationError as error:

            for mensaje in error.messages:

                messages.error(
                    request,
                    mensaje
                )

            return redirect(
                "orden_produccion_detalle",
                pk=lote.pk
            )

        messages.success(
            request,
            (
                f"Lote #{lote.pk} finalizado correctamente. "
                f"Se registraron {len(movimientos)} "
                f"movimientos de entrada en inventario."
            )
        )

        return redirect(
            "orden_produccion_detalle",
            pk=lote.pk
        )


# =====================================================
# 9. REGISTRO DE CONSUMO DE INSUMOS
# =====================================================

class ConsumoInsumosView(
    RolRequiredMixin,
    FormView
):

    template_name = "produccion/consumo_insumos.html"

    form_class = ConsumoInsumoForm

    success_url = reverse_lazy(
        "consumo_insumos"
    )

    roles_permitidos = ROLES_OPERACION_PRODUCCION

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["consumos"] = (
            ConsumoInsumoProduccion.objects
            .select_related(
                "lote",
                "insumo",
                "ubicacion",
                "movimiento",
            )
            .order_by("-created_at")[:100]
        )

        return ctx

    def form_valid(self, form):

        try:

            consumo = registrar_consumo(
                lote=form.cleaned_data["lote"],

                insumo=form.cleaned_data["insumo"],

                ubicacion=form.cleaned_data["ubicacion"],

                cantidad=form.cleaned_data["cantidad"],

                observaciones=form.cleaned_data[
                    "observaciones"
                ],
            )

        except ValidationError as error:

            form.add_error(
                None,
                error.messages
            )

            return self.form_invalid(form)

        messages.success(
            self.request,
            (
                f"Consumo registrado correctamente: "
                f"{consumo.cantidad} "
                f"{consumo.insumo.unidad} "
                f"de {consumo.insumo.nombre}."
            )
        )

        return super().form_valid(form)
