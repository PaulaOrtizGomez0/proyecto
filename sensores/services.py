
# sensores/services.py

from decimal import Decimal, InvalidOperation

from django.utils import timezone
from django.db import transaction
from django.contrib.auth import get_user_model

from .models import (
    Sensor,
    LecturaSensor,
    Alerta,
    ReglaControl,
)


User = get_user_model()


# ==========================================================
# 1. CONVERSION Y VALIDACION NUMERICA
# ==========================================================

def convertir_decimal(valor):

    try:
        numero = Decimal(str(valor))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("El valor del sensor no es numerico.")

    if not numero.is_finite():
        raise ValueError("El valor del sensor no es finito.")

    return numero


# ==========================================================
# 2. GENERACION CONTROLADA DE ALERTAS
# ==========================================================

def _generar_alerta(
    sensor,
    mensaje,
    severidad,
    regla=None
):
    """
    Crea una alerta o actualiza la existente si
    la misma condicion continua activa.

    Una alerta se identifica por:
    - Sensor.
    - Regla asociada (o ausencia de regla).
    """

    with transaction.atomic():

        alertas = Alerta.objects.select_for_update().filter(
            sensor=sensor,
            activa=True,
        )

        if regla is None:
            alertas = alertas.filter(regla__isnull=True)
        else:
            alertas = alertas.filter(regla=regla)

        alerta = alertas.order_by("-created_at").first()

        if alerta:

            cambios = []

            if alerta.mensaje != mensaje:
                alerta.mensaje = mensaje
                cambios.append("mensaje")

            if alerta.severidad != severidad:
                alerta.severidad = severidad
                cambios.append("severidad")

            if cambios:
                cambios.append("updated_at")
                alerta.save(update_fields=cambios)

            return alerta

        return Alerta.objects.create(
            sensor=sensor,
            regla=regla,
            mensaje=mensaje,
            severidad=severidad,
            activa=True,
        )


# ==========================================================
# 3. CIERRE DE ALERTAS RECUPERADAS
# ==========================================================

def _cerrar_alertas(sensor, regla=None):
    """
    Desactiva las alertas cuya condicion ya no se cumple.

    Conserva los registros historicos.
    No modifica el estado de atencion del usuario.
    """

    with transaction.atomic():

        alertas = Alerta.objects.filter(
            sensor=sensor,
            activa=True,
        )

        if regla is None:
            alertas = alertas.filter(regla__isnull=True)
        else:
            alertas = alertas.filter(regla=regla)

        return alertas.update(
            activa=False,
            updated_at=timezone.now(),
        )


# ==========================================================
# 4. REGISTRO AUTOMATICO DE LECTURAS MQTT / REST
# ==========================================================

def registrar_lectura(
    sensor_codigo: str,
    valor: float
):
    """
    Registra una lectura y actualiza el estado del sensor.

    Tambien:
    - Evalua los rangos configurados.
    - Genera alertas sin duplicaciones.
    - Evalúa las reglas de monitoreo y genera alertas.
    """

    numero = convertir_decimal(valor)

    try:

        with transaction.atomic():

            sensor = (
                Sensor.objects
                .select_for_update()
                .get(codigo=sensor_codigo)
            )

            if not sensor.activo:

                print(
                    f"Sensor {sensor.codigo} desactivado. "
                    "Lectura ignorada."
                )

                return None

            lectura = LecturaSensor.objects.create(
                sensor=sensor,
                valor=numero,
                fecha_hora=timezone.now(),
            )

            # ------------------------------------------
            # EVALUAR RANGOS DEL SENSOR
            # ------------------------------------------

            mensaje = None
            severidad = None

            if (
                sensor.rango_min is not None
                and numero < sensor.rango_min
            ):

                mensaje = f"Valor bajo: {numero}"
                severidad = "WARNING"

                sensor.estado = "FUERA_RANGO"

            elif (
                sensor.rango_max is not None
                and numero > sensor.rango_max
            ):

                mensaje = f"Valor alto: {numero}"
                severidad = "CRITICA"

                sensor.estado = "FUERA_RANGO"

            else:

                sensor.estado = "OK"

            sensor.save(update_fields=["estado"])

            # ------------------------------------------
            # CREAR O ACTUALIZAR ALERTA DE RANGO
            # ------------------------------------------

            if mensaje:

                _generar_alerta(
                    sensor=sensor,
                    mensaje=mensaje,
                    severidad=severidad,
                )

            else:

                _cerrar_alertas(sensor)

            # ------------------------------------------
            # EVALUAR REGLAS DE MONITOREO
            # ------------------------------------------

            evaluar_reglas(sensor, numero)

            return lectura

    except Sensor.DoesNotExist:

        print(
            f"Sensor {sensor_codigo} no existe en BD."
        )

        return None


# ==========================================================
# 5. EVALUACION DE REGLAS DE MONITOREO
# ==========================================================

def evaluar_reglas(sensor, valor):
    """
    Evalúa las reglas de monitoreo asociadas al sensor.

    Las reglas únicamente generan o cierran alertas.
    No controlan bombas, relés ni otros dispositivos físicos.
    """

    numero = convertir_decimal(valor)

    with transaction.atomic():

        reglas = ReglaControl.objects.filter(sensor=sensor)

        for regla in reglas:

            # Si una regla fue desactivada, cerrar cualquier alerta
            # que haya quedado activa por esa regla.
            if not regla.activo:
                _cerrar_alertas(
                    sensor=sensor,
                    regla=regla,
                )
                continue

            if regla.condicion == "MAYOR":
                cumplida = numero > regla.umbral
                severidad = "CRITICA"

            elif regla.condicion == "MENOR":
                cumplida = numero < regla.umbral
                severidad = "WARNING"

            elif regla.condicion == "IGUAL":
                cumplida = numero == regla.umbral
                severidad = "WARNING"

            else:
                # Una condición desconocida no debe generar alertas.
                _cerrar_alertas(
                    sensor=sensor,
                    regla=regla,
                )
                continue

            if cumplida:
                _generar_alerta(
                    sensor=sensor,
                    regla=regla,
                    mensaje=regla.mensaje,
                    severidad=severidad,
                )
            else:
                _cerrar_alertas(
                    sensor=sensor,
                    regla=regla,
                )


def activar_sensor(
    sensor_id: int,
    activo: bool,
    usuario: User
):
    """
    Activa o desactiva un sensor desde el panel ADMIN.
    """

    with transaction.atomic():

        sensor = Sensor.objects.select_for_update().get(
            pk=sensor_id
        )

        sensor.activo = activo

        sensor.save(
            update_fields=["activo"]
        )

        Alerta.objects.create(
            sensor=sensor,
            mensaje=(
                f"{usuario.username} "
                f"{'activo' if activo else 'desactivo'} "
                f"el sensor {sensor.codigo}"
            ),
            severidad="INFO",
            activa=False,
        )

        return sensor


def actualizar_umbrales(
    sensor_id: int,
    rango_min: Decimal,
    rango_max: Decimal,
    usuario: User
):
    """
    Actualiza los umbrales de un sensor.
    """

    with transaction.atomic():

        sensor = Sensor.objects.select_for_update().get(
            pk=sensor_id
        )

        minimo = (
            convertir_decimal(rango_min)
            if rango_min is not None
            else None
        )

        maximo = (
            convertir_decimal(rango_max)
            if rango_max is not None
            else None
        )

        if (
            minimo is not None
            and maximo is not None
            and minimo >= maximo
        ):
            raise ValueError(
                "El rango minimo debe ser inferior al maximo."
            )

        sensor.rango_min = minimo
        sensor.rango_max = maximo

        sensor.save(
            update_fields=[
                "rango_min",
                "rango_max",
            ]
        )

        Alerta.objects.create(
            sensor=sensor,
            mensaje=(
                f"{usuario.username} ajusto los umbrales "
                f"({minimo} - {maximo})"
            ),
            severidad="INFO",
            activa=False,
        )

        return sensor
