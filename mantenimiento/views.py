from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import TemplateView, FormView, ListView

from core.mixins import RolRequiredMixin

from .forms import RegistroMantenimientoForm
from .models import (
    ComponenteFiltracion,
    Mantenimiento,
    DetalleMantenimiento
)
from .registro import registrar_mantenimiento
from .services import resumen_mantenimiento


class AccesoMantenimientoMixin(RolRequiredMixin):

    roles_permitidos = ["ADMIN", "GERENTE"]

    def test_func(self):
        return (
            self.request.user.is_authenticated
            and self.request.user.is_active
            and super().test_func()
        )


class MantenimientoDashboardView(
    AccesoMantenimientoMixin,
    TemplateView
):

    template_name = "mantenimiento/dashboard.html"

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        origen = self.request.GET.get("origen", "REAL")

        if origen not in ("REAL", "SIMULADO"):
            origen = "REAL"

        ctx["origen"] = origen
        ctx["resumen"] = resumen_mantenimiento(
            origen=origen
        )

        ctx["mantenciones_recientes"] = (
            Mantenimiento.objects
            .filter(activo=True, origen=origen)
            .select_related(
                "responsable",
                "registrado_por",
                "gasto_financiero"
            )
            .prefetch_related("detalles__componente")
            .order_by("-fecha", "-id")[:10]
        )

        ctx["puede_registrar"] = (
            self.request.user.rol == "ADMIN"
            or self.request.user.is_superuser
        )

        return ctx


class MantenimientoCreateView(
    AccesoMantenimientoMixin,
    FormView
):

    roles_permitidos = ["ADMIN"]

    template_name = "mantenimiento/registro.html"
    form_class = RegistroMantenimientoForm

    def get_initial(self):

        initial = super().get_initial()

        initial.update({
            "origen": self.obtener_origen() or "REAL",
            "tipo": "PREVENTIVO",
            "accion": "COMPLETO"
        })

        return initial


    def obtener_origen(self):

        origen = self.request.GET.get("origen")

        if origen in ("REAL", "SIMULADO"):
            return origen

        return None

    def get_form(self, form_class=None):

        form = super().get_form(form_class)

        origen = self.obtener_origen()

        if origen is not None:
            form.fields["origen"].disabled = True

        return form

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        componentes = ctx["form"].fields["componentes"].queryset

        ctx["frecuencias_filtros"] = {
            str(pk): {
                "codigo": codigo,
                "meses": meses
            }
            for pk, codigo, meses in componentes.values_list(
                "pk",
                "codigo",
                "frecuencia_meses"
            )
        }

        ctx["origen_fijado"] = self.obtener_origen()

        ctx["origen_regreso"] = (
            self.obtener_origen() or "REAL"
        )

        return ctx

    def form_valid(self, form):

        try:
            mantencion = registrar_mantenimiento(
                form,
                self.request.user
            )

        except ValidationError as error:

            form.add_error(None, error)
            return self.form_invalid(form)

        messages.success(
            self.request,
            "Mantencion registrada correctamente."
        )

        destino = reverse("mantenimiento:dashboard")

        return redirect(
            f"{destino}?origen={mantencion.origen}"
        )


class HistorialComponenteView(
    AccesoMantenimientoMixin,
    ListView
):

    template_name = "mantenimiento/historial.html"
    context_object_name = "historial"
    paginate_by = 20

    def get_queryset(self):

        self.componente = get_object_or_404(
            ComponenteFiltracion.objects.select_related("etapa"),
            codigo=self.kwargs["codigo"]
        )

        self.origen = self.request.GET.get(
            "origen",
            "REAL"
        )

        if self.origen not in ("REAL", "SIMULADO"):
            self.origen = "REAL"

        return (
            DetalleMantenimiento.objects
            .filter(
                componente=self.componente,
                mantenimiento__origen=self.origen
            )
            .select_related(
                "componente",
                "mantenimiento",
                "mantenimiento__responsable",
                "mantenimiento__registrado_por",
                "mantenimiento__gasto_financiero"
            )
            .order_by(
                "-mantenimiento__fecha",
                "-mantenimiento__id"
            )
        )

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["componente"] = self.componente
        ctx["origen"] = self.origen

        return ctx


from .forms import ConfigurarFrecuenciaForm
from .configuracion import actualizar_frecuencia


class ConfigurarFrecuenciaView(
    AccesoMantenimientoMixin,
    FormView
):

    roles_permitidos = ["ADMIN"]

    template_name = "mantenimiento/configuracion.html"
    form_class = ConfigurarFrecuenciaForm

    def dispatch(self, request, *args, **kwargs):

        return super().dispatch(request, *args, **kwargs)

    def obtener_componente(self):

        return get_object_or_404(
            ComponenteFiltracion.objects.select_related("etapa"),
            codigo=self.kwargs["codigo"],
            activo=True,
            etapa__activo=True
        )

    def get_initial(self):

        initial = super().get_initial()

        componente = self.obtener_componente()

        initial["frecuencia_meses"] = componente.frecuencia_meses

        return initial

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        ctx["componente"] = self.obtener_componente()

        return ctx

    def form_valid(self, form):

        componente = self.obtener_componente()

        try:

            actualizar_frecuencia(
                componente.pk,
                form.cleaned_data["frecuencia_meses"],
                form.cleaned_data["motivo"],
                self.request.user
            )

        except ValidationError as error:

            form.add_error(None, error)

            return self.form_invalid(form)

        messages.success(
            self.request,
            "Frecuencia preventiva guardada correctamente."
        )

        return redirect("mantenimiento:dashboard")


from .forms import AnularMantenimientoForm
from .anulacion import anular_mantenimiento


class AnularMantenimientoView(
    AccesoMantenimientoMixin,
    FormView
):

    roles_permitidos = ["ADMIN"]

    template_name = "mantenimiento/anulacion.html"
    form_class = AnularMantenimientoForm

    def obtener_mantencion(self):

        return get_object_or_404(
            Mantenimiento.objects
            .select_related(
                "responsable",
                "registrado_por",
                "gasto_financiero"
            )
            .prefetch_related("detalles__componente"),
            pk=self.kwargs["pk"]
        )

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        mantencion = self.obtener_mantencion()

        ctx["mantencion"] = mantencion

        ctx["puede_anular"] = (
            mantencion.activo
            and mantencion.gasto_financiero_id is None
        )

        return ctx

    def form_valid(self, form):

        mantencion = self.obtener_mantencion()

        try:

            anulada = anular_mantenimiento(
                mantencion.pk,
                form.cleaned_data["motivo"],
                self.request.user
            )

        except ValidationError as error:

            form.add_error(None, error)

            return self.form_invalid(form)

        messages.success(
            self.request,
            (
                "Mantencion anulada correctamente. "
                "El historial se ha conservado y "
                "el calendario preventivo fue actualizado."
            )
        )

        destino = reverse("mantenimiento:dashboard")

        return redirect(
            f"{destino}?origen={anulada.origen}"
        )


from .forms import IntegracionFinancieraForm
from .finanzas import (
    vincular_gasto_mantenimiento,
    crear_gasto_mantenimiento
)


class IntegracionFinancieraView(
    AccesoMantenimientoMixin,
    FormView
):

    roles_permitidos = ["ADMIN"]

    template_name = "mantenimiento/finanzas.html"
    form_class = IntegracionFinancieraForm

    def obtener_mantencion(self):

        return get_object_or_404(
            Mantenimiento.objects
            .select_related("gasto_financiero")
            .prefetch_related("detalles__componente"),
            pk=self.kwargs["pk"]
        )

    def get_form_kwargs(self):

        kwargs = super().get_form_kwargs()

        kwargs["mantenimiento"] = self.obtener_mantencion()

        return kwargs

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        mantencion = self.obtener_mantencion()

        ctx["mantencion"] = mantencion

        ctx["puede_integrar"] = (
            mantencion.activo
            and mantencion.gasto_financiero_id is None
            and mantencion.costo_total is not None
            and mantencion.costo_total > 0
            and mantencion.tipo != "ANTECEDENTE"
        )

        return ctx

    def form_valid(self, form):

        mantencion = self.obtener_mantencion()

        if (
            not mantencion.activo
            or mantencion.gasto_financiero_id is not None
            or not mantencion.costo_total
            or mantencion.costo_total <= 0
            or mantencion.tipo == "ANTECEDENTE"
        ):

            form.add_error(
                None,
                "Esta mantencion no admite integracion financiera."
            )

            return self.form_invalid(form)

        datos = form.cleaned_data

        try:

            if datos["operacion"] == "VINCULAR":

                vincular_gasto_mantenimiento(
                    mantencion.pk,
                    datos["gasto"].pk,
                    self.request.user
                )

                mensaje = (
                    "Gasto vinculado correctamente. "
                    "No se generaron gastos adicionales."
                )

            elif datos["operacion"] == "CREAR":

                gasto = crear_gasto_mantenimiento(
                    mantencion.pk,
                    datos["motivo"],
                    datos["confirmar"],
                    self.request.user
                )

                mensaje = (
                    f"Gasto #{gasto.pk} generado correctamente. "
                    "Estado: pendiente de pago."
                )

            else:

                raise ValidationError(
                    "Operacion financiera no valida."
                )

        except ValidationError as error:

            form.add_error(None, error)

            return self.form_invalid(form)

        messages.success(self.request, mensaje)

        destino = reverse("mantenimiento:dashboard")

        return redirect(
            f"{destino}?origen={mantencion.origen}"
        )


from .forms import DesvincularGastoForm
from .finanzas import desvincular_gasto_mantenimiento


class DesvincularGastoView(
    AccesoMantenimientoMixin,
    FormView
):

    roles_permitidos = ["ADMIN"]

    template_name = "mantenimiento/desvincular.html"
    form_class = DesvincularGastoForm

    def obtener_mantencion(self):

        return get_object_or_404(
            Mantenimiento.objects
            .select_related(
                "gasto_financiero",
                "responsable",
                "registrado_por"
            )
            .prefetch_related("detalles__componente"),
            pk=self.kwargs["pk"]
        )

    def get_initial(self):

        initial = super().get_initial()

        mantencion = self.obtener_mantencion()

        initial["gasto_esperado_id"] = (
            mantencion.gasto_financiero_id
        )

        return initial

    def get_context_data(self, **kwargs):

        ctx = super().get_context_data(**kwargs)

        mantencion = self.obtener_mantencion()

        ctx["mantencion"] = mantencion
        ctx["gasto"] = mantencion.gasto_financiero

        ctx["puede_desvincular"] = (
            mantencion.activo
            and mantencion.gasto_financiero_id is not None
        )

        return ctx

    def form_valid(self, form):

        mantencion = self.obtener_mantencion()

        datos = form.cleaned_data

        try:

            desvincular_gasto_mantenimiento(
                mantenimiento_id=mantencion.pk,
                gasto_esperado_id=datos["gasto_esperado_id"],
                motivo=datos["motivo"],
                confirmar=datos["confirmar"],
                usuario=self.request.user
            )

        except ValidationError as error:

            form.add_error(None, error)

            return self.form_invalid(form)

        messages.success(
            self.request,
            "Gasto desvinculado correctamente. "
            "El registro financiero y su estado de pago "
            "se conservaron sin modificaciones."
        )

        return redirect(
            "mantenimiento:finanzas",
            pk=mantencion.pk
        )

