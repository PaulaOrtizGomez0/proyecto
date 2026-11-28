# planta/views.py
import json
from django.views.generic import TemplateView
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_protect
from django.utils import timezone
from django.utils.timezone import localtime
from sensores.models import Sensor
from core.mixins import RolRequiredMixin
from core.decorators import rol_requerido
from .models import Estanque, InventarioBidones
from .services import obtener_stock_comercial_bidones
from produccion.models import LoteProduccion
from cuentas.models import Usuario


class EstadoEstanquesView(RolRequiredMixin, TemplateView):
    """
    Vista principal de monitoreo en planta.
    Muestra nivel, pH e inventario.
    Solo usa sensores activos vinculados a cada estanque.
    """
    template_name = "planta/estado_estanques.html"
    roles_permitidos = ["ADMIN", "GERENTE", "OPERARIO"]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        estanques = Estanque.objects.all().order_by("nombre")

        for e in estanques:
            # Inicializamos estado por defecto
            e.sensor_nivel_activo = True
            e.sensor_ph_activo = True

            # Sensor de nivel asociado al estanque actual
            sensor_nivel = Sensor.objects.filter(
                tipo__codigo="NIVEL", estanque=e
            ).first()

            if sensor_nivel:
                if not sensor_nivel.activo:
                    e.sensor_nivel_activo = False
                    e.nivel_agua = None
                    e.estado = "Sensor nivel desactivado"
            else:
                # Si no existe sensor nivel asociado
                e.sensor_nivel_activo = False

            # Sensor de pH asociado al estanque actual
            sensor_ph = Sensor.objects.filter(
                tipo__codigo="PH", estanque=e
            ).first()

            if sensor_ph:
                if not sensor_ph.activo:
                    e.sensor_ph_activo = False
                    e.ph_actual = None
                    e.estado = "Sensor pH desactivado"
            else:
                e.sensor_ph_activo = False

        # Inventario IR (no depende de sensores nivel/pH)
        inventario = InventarioBidones.objects.filter(pk=1).first()

        ctx.update({
            "hoy": timezone.localdate(),
            "estanques": estanques,
            "inventario": inventario,
            "stock_comercial": obtener_stock_comercial_bidones(),
        })
        return ctx







class ControlPlantaView(RolRequiredMixin, TemplateView):
    template_name = "planta/control_planta.html"
    roles_permitidos = ["ADMIN", "OPERARIO"]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["estanques"] = Estanque.objects.all().order_by("nombre")
        ctx["sensores"] = (
            Sensor.objects
            .filter(activo=True)
            .select_related("tipo", "estanque")
            .order_by("tipo__codigo", "codigo")
        )
        ctx["inventario"] = (
            InventarioBidones.objects
            .filter(pk=1)
            .first()
        )
        ctx["stock_comercial"] = obtener_stock_comercial_bidones()
        ctx["ultimos_lotes"] = (
            LoteProduccion.objects
            .all()
            .order_by("-created_at")[:5]
        )
        return ctx


@rol_requerido("ADMIN", "GERENTE", "OPERARIO")
def estado_estanques_api(request):
    """
    API de monitoreo de estanques e inventario.
    Entrega valores actuales recibidos desde ESP32 mediante MQTT.
    """

    data = {
        "estanques": [],
        "inventario": None,
        "stock_comercial": obtener_stock_comercial_bidones()
    }

    estanques = Estanque.objects.all().order_by("nombre")

    for e in estanques:

        est_data = {
            "id": e.id,
            "nombre": e.nombre,
            "tipo": e.get_tipo_display(),
            "estado": e.estado,

            "capacidad_litros": float(
                e.capacidad_litros or 0
            ),

            "volumen_actual_litros": float(
                e.volumen_actual_litros or 0
            ),

            "nivel_porcentaje": float(
                e.nivel_porcentaje or 0
            ),

            # Valores del sensor pH
            "ph": None,
            "ph_estimado": None,
            "ph_calibrado": False,
            "ph_raw": None,
            "ph_raw_filtrado": None,
        }

        # ==========================================
        # 1. SENSOR DE NIVEL
        # ==========================================

        s_nivel = Sensor.objects.filter(
            tipo__codigo="NIVEL",
            estanque=e
        ).first()

        if s_nivel:

            if not s_nivel.activo:

                est_data["estado"] = (
                    "Sensor nivel desactivado"
                )

                est_data["nivel_porcentaje"] = 0

        # ==========================================
        # 2. SENSOR pH
        # INDEPENDIENTE DEL SENSOR DE NIVEL
        # ==========================================

        s_ph = Sensor.objects.filter(
            tipo__codigo="PH",
            estanque=e
        ).first()

        if s_ph:

            if not s_ph.activo:

                est_data["estado"] = (
                    "Sensor pH desactivado"
                )

            else:

                # pH calibrado
                ph_actual = e.ph_actual

                calibrado = bool(
                    getattr(e, "ph_calibrado", False)
                )

                est_data["ph"] = (
                    float(ph_actual)
                    if ph_actual is not None and calibrado
                    else None
                )

                est_data["ph_calibrado"] = calibrado

                # pH estimado provisional
                ph_estimado = getattr(
                    e,
                    "ph_estimado",
                    None
                )

                est_data["ph_estimado"] = (
                    round(float(ph_estimado), 2)
                    if ph_estimado is not None
                    else None
                )

                # RAW original
                ph_raw = getattr(
                    e,
                    "ph_raw",
                    None
                )

                est_data["ph_raw"] = (
                    int(ph_raw)
                    if ph_raw is not None
                    else None
                )

                # RAW filtrado
                ph_raw_filtrado = getattr(
                    e,
                    "ph_raw_filtrado",
                    None
                )

                est_data["ph_raw_filtrado"] = (
                    int(ph_raw_filtrado)
                    if ph_raw_filtrado is not None
                    else None
                )

        data["estanques"].append(est_data)

    # ==========================================
    # 3. INVENTARIO DE BIDONES
    # ==========================================

    inv = InventarioBidones.objects.filter(pk=1).first()

    if inv:

        data["inventario"] = {
            "stock_10": inv.stock_10,
            "stock_20": inv.stock_20,
            "modo_pendiente": inv.modo_pendiente,
            "tipo_pendiente": inv.tipo_pendiente,
            "ultimo_contador_esp": inv.ultimo_contador_esp,
            "ultima_accion": inv.ultima_accion,

            "updated_at": localtime(
                inv.updated_at
            ).strftime("%H:%M:%S"),
        }

    return JsonResponse(data)



# ============================================
# API SEGURA - SELECCION DE INVENTARIO
# ============================================

@login_required
@csrf_protect
@require_POST
def inventario_set_selection_api(request):

    # Solo ADMIN, OPERARIO y superusuario.
    usuario = request.user

    autorizado = (
        usuario.is_superuser
        or usuario.rol in (
            Usuario.Rol.ADMIN,
            Usuario.Rol.OPERARIO,
        )
    )

    if not autorizado:
        return JsonResponse(
            {
                "ok": False,
                "error": "No tiene permisos para modificar el inventario."
            },
            status=403
        )

    # Validar formato JSON.
    try:
        payload = json.loads(
            request.body.decode("utf-8")
        )

        if not isinstance(payload, dict):
            raise ValueError("Se esperaba un objeto JSON.")

    except (ValueError, UnicodeDecodeError):
        return JsonResponse(
            {
                "ok": False,
                "error": "JSON invalido."
            },
            status=400
        )

    # Solo obtener valores para realizar la validacion.
    modo_solicitado = payload.get("mode")
    tipo_solicitado = payload.get("type")

    if modo_solicitado is not None:
        if not isinstance(modo_solicitado, str):
            return JsonResponse(
                {"ok": False, "error": "Modo invalido."},
                status=400
            )
        modo_solicitado = modo_solicitado.upper()

    if tipo_solicitado is not None:
        if not isinstance(tipo_solicitado, str):
            return JsonResponse(
                {"ok": False, "error": "Tipo invalido."},
                status=400
            )
        tipo_solicitado = tipo_solicitado.upper()

    # Actualizacion atomica.
    from django.db import transaction

    with transaction.atomic():

        inv, _ = (
            InventarioBidones.objects
            .select_for_update()
            .get_or_create(id=1)
        )

        mode = (
            modo_solicitado
            or inv.modo_pendiente
            or "NONE"
        )

        typ = (
            tipo_solicitado
            or inv.tipo_pendiente
            or "L10"
        )

        if mode not in ("IN", "OUT", "NONE"):
            return JsonResponse(
                {
                    "ok": False,
                    "error": "Modo invalido."
                },
                status=400
            )

        if typ not in ("L10", "L20"):
            return JsonResponse(
                {
                    "ok": False,
                    "error": "Tipo invalido."
                },
                status=400
            )

        inv.modo_pendiente = mode
        inv.tipo_pendiente = typ

        inv.ultima_accion = (
            f"Seleccion: {mode}/{typ} "
            f"por {usuario.username}"
        )

        inv.save(
            update_fields=[
                "modo_pendiente",
                "tipo_pendiente",
                "ultima_accion",
                "updated_at",
            ]
        )

    return JsonResponse(
        {
            "ok": True,
            "mode": mode,
            "type": typ
        }
    )
