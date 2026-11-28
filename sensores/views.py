
# sensores/views.py

from decimal import Decimal
from django.db.models import Avg, Min, Max
from django.contrib.auth.decorators import user_passes_test
from django.urls import reverse_lazy
from django.shortcuts import render, redirect
from django.views.generic import (
    TemplateView,
    ListView,
    DetailView,
    CreateView,
    UpdateView,
)
from django.contrib import messages
from django.utils import timezone

from core.mixins import RolRequiredMixin

from .models import (
    Sensor,
    LecturaSensor,
    Alerta,
    ReglaControl,
)

from .services import (
    activar_sensor,
    actualizar_umbrales,
)


# ============================================================
# DASHBOARD GENERAL PLANTA + IOT
# ============================================================

class DashboardPlantaView(RolRequiredMixin, TemplateView):

    template_name = "sensores/dashboard.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        sensores_activos = Sensor.objects.filter(activo=True)

        total_sensores = Sensor.objects.count()

        alertas_abiertas = Alerta.objects.filter(
            atendida=False
        ).count()

        ultimas_lecturas = (
            LecturaSensor.objects
            .select_related("sensor")
            .filter(sensor__activo=True)
            .order_by("-fecha_hora")[:10]
        )

        context.update({
            "total_sensores": total_sensores,
            "sensores_activos": sensores_activos.count(),
            "alertas_abiertas": alertas_abiertas,
            "ultimas_lecturas": ultimas_lecturas,
        })

        return context


# ============================================================
# SENSORES
# ============================================================

class SensorListView(RolRequiredMixin, ListView):

    model = Sensor
    template_name = "sensores/lista_sensores.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]
    context_object_name = "sensores"
    paginate_by = 20

    def get_queryset(self):

        return Sensor.objects.filter(activo=True)


class SensorDetailView(RolRequiredMixin, DetailView):

    model = Sensor
    template_name = "sensores/detalle_sensor.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]
    context_object_name = "sensor"

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        sensor = self.object

        lecturas_recientes = (
            LecturaSensor.objects
            .filter(sensor=sensor)
            .order_by("-fecha_hora")[:20]
        )

        alertas_sensor = (
            Alerta.objects
            .filter(sensor=sensor)
            .order_by("-created_at")[:10]
        )

        context.update({
            "lecturas_recientes": lecturas_recientes,
            "alertas_sensor": alertas_sensor,
        })

        return context


# ============================================================
# ALERTAS
# ============================================================

class AlertaListView(RolRequiredMixin, ListView):

    model = Alerta
    template_name = "sensores/alertas_list.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]
    context_object_name = "alertas"
    paginate_by = 20

    def get_queryset(self):

        qs = super().get_queryset().select_related("sensor")

        estado = self.request.GET.get("estado")

        if estado:
            qs = qs.filter(
                atendida=(estado == "ATENDIDA")
            )

        return qs.order_by("-created_at")


class AlertaDetailView(RolRequiredMixin, DetailView):

    model = Alerta
    template_name = "sensores/alerta_detalle.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]
    context_object_name = "alerta"


# ============================================================
# REGLAS DE MONITOREO (OPERARIO / ADMIN)
# ============================================================

class ReglaListView(RolRequiredMixin, ListView):

    model = ReglaControl
    template_name = "sensores/reglas_list.html"
    roles_permitidos = ["ADMIN", "OPERARIO"]
    context_object_name = "reglas"
    paginate_by = 20

    def get_queryset(self):

        return (
            ReglaControl.objects
            .select_related("sensor")
            .order_by("sensor__codigo")
        )


class ReglaCreateView(RolRequiredMixin, CreateView):

    model = ReglaControl

    fields = [
        "nombre",
        "sensor",
        "condicion",
        "umbral",
        "mensaje",
        "activo",
    ]

    template_name = "sensores/regla_form.html"

    success_url = reverse_lazy("reglas_list")

    roles_permitidos = ["ADMIN", "OPERARIO"]

    def form_valid(self, form):

        messages.success(
            self.request,
            "Regla de monitoreo creada correctamente."
        )

        return super().form_valid(form)


class ReglaUpdateView(RolRequiredMixin, UpdateView):

    model = ReglaControl

    fields = [
        "nombre",
        "sensor",
        "condicion",
        "umbral",
        "mensaje",
        "activo",
    ]

    template_name = "sensores/regla_form.html"

    success_url = reverse_lazy("reglas_list")

    roles_permitidos = ["ADMIN", "OPERARIO"]

    def form_valid(self, form):

        messages.success(
            self.request,
            "Regla de monitoreo actualizada correctamente."
        )

        return super().form_valid(form)



# ============================================================
# HISTORIAL DE LECTURAS Y GRAFICOS IOT
# ============================================================

class LecturasHistorialView(RolRequiredMixin, ListView):

    model = LecturaSensor
    template_name = "sensores/lectura_historial.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]
    context_object_name = "lecturas"
    paginate_by = 50

    # --------------------------------------------------------
    # CONSULTA Y FILTRADO DE LECTURAS
    # --------------------------------------------------------

    def get_queryset(self):

        qs = (
            LecturaSensor.objects
            .select_related("sensor")
            .filter(sensor__activo=True)
            .order_by("-fecha_hora")
        )

        sensor_id = self.request.GET.get("sensor", "")

        if sensor_id.isdigit():

            qs = qs.filter(sensor_id=int(sensor_id))

        return qs

    # --------------------------------------------------------
    # CONTEXTO Y DATOS PARA LOS GRAFICOS
    # --------------------------------------------------------

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        sensor_id = self.request.GET.get("sensor", "")

        # Sensores disponibles para el filtro.

        context["sensores"] = (
            Sensor.objects
            .filter(activo=True)
            .order_by("codigo")
        )

        context["selected_sensor_id"] = sensor_id

        # Identificar sensor seleccionado.

        sensor_seleccionado = None

        if sensor_id.isdigit():

            sensor_seleccionado = (
                Sensor.objects
                .filter(
                    pk=int(sensor_id),
                    activo=True
                )
                .first()
            )

        context["sensor_seleccionado"] = sensor_seleccionado

        # ====================================================
        # CASO 1: SENSOR SELECCIONADO
        # ====================================================

        if sensor_seleccionado:

            registros = list(
                LecturaSensor.objects
                .filter(sensor=sensor_seleccionado)
                .order_by("-fecha_hora")[:100]
            )

            registros.reverse()

            etiquetas = []
            valores = []

            for lectura in registros:

                fecha = lectura.fecha_hora

                if timezone.is_aware(fecha):
                    fecha = timezone.localtime(fecha)

                etiquetas.append(
                    fecha.strftime("%d/%m %H:%M:%S")
                )

                valores.append(
                    float(lectura.valor)
                )

            chart_data = {

                "labels": etiquetas,

                "selected_values": valores,

                "selected_unit": sensor_seleccionado.unidad,

                "selected_code": sensor_seleccionado.codigo,

            }

            sensor_estadisticas = sensor_seleccionado

        # ====================================================
        # CASO 2: TODOS LOS SENSORES
        # ====================================================

        else:

            codigos = [
                "PH_ESTIMADO",
                "PH_RAW",
                "PH_RAW_FILTRADO",
            ]

            valores = {
                codigo: {}
                for codigo in codigos
            }

            momentos = set()

            # Recuperar últimas 100 lecturas por sensor.

            for codigo in codigos:

                registros = list(
                    LecturaSensor.objects
                    .filter(
                        sensor__codigo=codigo,
                        sensor__activo=True
                    )
                    .order_by("-fecha_hora")[:100]
                )

                registros.reverse()

                for lectura in registros:

                    fecha = lectura.fecha_hora

                    if timezone.is_aware(fecha):

                        fecha = timezone.localtime(fecha)

                    momento = fecha.replace(
                        microsecond=0
                    )

                    valores[codigo][momento] = float(
                        lectura.valor
                    )

                    momentos.add(momento)

            momentos = sorted(momentos)

            etiquetas = [
                momento.strftime("%d/%m %H:%M:%S")
                for momento in momentos
            ]

            chart_data = {

                "labels": etiquetas,

                "ph": [
                    valores["PH_ESTIMADO"].get(momento)
                    for momento in momentos
                ],

                "raw": [
                    valores["PH_RAW"].get(momento)
                    for momento in momentos
                ],

                "raw_filtrado": [
                    valores["PH_RAW_FILTRADO"].get(momento)
                    for momento in momentos
                ],

            }

            # Estadísticas generales:
            # se utiliza pH estimado como referencia,
            # sin presentarlo como calibrado.

            sensor_estadisticas = (
                Sensor.objects
                .filter(
                    codigo="PH_ESTIMADO",
                    activo=True
                )
                .first()
            )

        context["chart_data"] = chart_data

        # ====================================================
        # ESTADISTICAS DEL SENSOR
        # ====================================================

        if sensor_estadisticas:

            historial = LecturaSensor.objects.filter(
                sensor=sensor_estadisticas
            )

            resumen = historial.aggregate(
                promedio=Avg("valor"),
                minimo=Min("valor"),
                maximo=Max("valor"),
            )

            context["estadisticas"] = {

                "total": historial.count(),

                "promedio": resumen["promedio"],

                "minimo": resumen["minimo"],

                "maximo": resumen["maximo"],

            }

            context["ultima_lectura"] = (
                historial
                .order_by("-fecha_hora")
                .first()
            )

            context["estadisticas_sensor"] = (
                sensor_estadisticas.codigo
            )

        else:

            context["estadisticas"] = {
                "total": 0,
                "promedio": None,
                "minimo": None,
                "maximo": None,
            }

            context["ultima_lectura"] = None

            context["estadisticas_sensor"] = "Sin datos"

        return context



# ============================================================
# BLOQUE EXCLUSIVO PARA ADMINISTRADOR
# ============================================================

def es_admin(user):

    return (
        user.is_authenticated
        and (
            user.is_superuser
            or getattr(user, "rol", None) == "ADMIN"
        )
    )


# ============================================================
# HISTORICO AVANZADO DE SENSORES
# ============================================================

@user_passes_test(es_admin)
def historico_sensores(request):

    sensores = Sensor.objects.all()

    sensor_id = request.GET.get("sensor")

    desde = request.GET.get("desde")

    hasta = request.GET.get("hasta")

    lecturas = (
        LecturaSensor.objects
        .all()
        .select_related("sensor")
    )

    if sensor_id:

        lecturas = lecturas.filter(
            sensor_id=sensor_id
        )

    if desde and hasta:

        lecturas = lecturas.filter(
            fecha_hora__range=[desde, hasta]
        )

    return render(
        request,
        "sensores/historico_admin.html",
        {
            "sensores": sensores,
            "lecturas": lecturas.order_by(
                "-fecha_hora"
            )[:500],
        }
    )


# ============================================================
# CONFIGURACION DE UMBRALES
# ============================================================

@user_passes_test(es_admin)
def configurar_umbrales(request):

    sensores = Sensor.objects.all()

    if request.method == "POST":

        sensor_id = request.POST.get("sensor_id")

        rmin = Decimal(
            request.POST.get("rango_min")
        )

        rmax = Decimal(
            request.POST.get("rango_max")
        )

        actualizar_umbrales(
            sensor_id,
            rmin,
            rmax,
            request.user
        )

        messages.success(
            request,
            "Umbrales actualizados correctamente."
        )

        return redirect("configurar_umbrales")

    return render(
        request,
        "sensores/configurar_umbrales.html",
        {
            "sensores": sensores,
        }
    )


# ============================================================
# ACTIVAR / DESACTIVAR SENSORES
# ============================================================

@user_passes_test(es_admin)
def activar_desactivar_sensor(request):

    sensores = Sensor.objects.all()

    if request.method == "POST":

        sensor_id = request.POST.get("sensor_id")

        activo = request.POST.get("activo") == "1"

        activar_sensor(
            sensor_id,
            activo,
            request.user
        )

        messages.success(
            request,
            "Sensor actualizado correctamente."
        )

        return redirect(
            "activar_desactivar_sensor"
        )

    return render(
        request,
        "sensores/activar_desactivar.html",
        {
            "sensores": sensores,
        }
    )
