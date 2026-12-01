import json
import math
import os
import time
from decimal import Decimal

import paho.mqtt.client as mqtt

from django.core.management.base import BaseCommand
from django.db import transaction, close_old_connections
from django.utils import timezone

from planta.models import Estanque, InventarioBidones
from sensores.models import Sensor, TipoSensor
from sensores.services import registrar_lectura


# ======================================================
# 1. CONFIGURACION MQTT
# ======================================================

TOPIC = "planta/datos"

TANQUE_CRUDO = "tanque 1"
TANQUE_PURIFICADA = "TANQUE 2"

DEBOUNCE_IR = 0.25
INTERVALO_HISTORIAL_SEG = 10.0


# ======================================================
# 2. FUNCIONES DE ESTADO
# ======================================================

def estado_por_pct(nivel_pct):

    if nivel_pct >= 80:
        return "ALTO"

    elif nivel_pct >= 40:
        return "NORMAL"

    elif nivel_pct >= 20:
        return "BAJO"

    return "CRITICO"


def estado_por_ph(ph):

    return "OK" if 6.5 <= ph <= 8.5 else "ALERTA"


# ======================================================
# 3. VALIDACIONES
# ======================================================

def validar_numero(valor, nombre):

    try:
        numero = float(valor)

    except (TypeError, ValueError):

        raise ValueError(
            f"{nombre} no es numerico"
        )

    if not math.isfinite(numero):

        raise ValueError(
            f"{nombre} no es finito"
        )

    return numero


def validar_raw(valor, nombre):

    if valor is None:
        return None

    numero = validar_numero(
        valor,
        nombre
    )

    if (
        not numero.is_integer()
        or not 0 <= numero <= 4095
    ):

        raise ValueError(
            f"{nombre} debe estar entre 0 y 4095"
        )

    return int(numero)


# ======================================================
# 4. COMANDO DJANGO
# ======================================================

class Command(BaseCommand):

    help = (
        "Recibe datos MQTT, actualiza estanques, "
        "procesa inventario IR y registra historial."
    )

    def add_arguments(self, parser):

        parser.add_argument(
            "--host",
            default=os.getenv("MQTT_HOST", "127.0.0.1")
        )

        parser.add_argument(
            "--port",
            type=int,
            default=os.getenv("MQTT_PORT", "1883")
        )

    def handle(self, *args, **opts):

        topic = os.getenv("MQTT_TOPIC", TOPIC)
        host = opts["host"]
        port = opts["port"]

        # ==============================================
        # 1. VERIFICAR ESTANQUES
        # ==============================================

        try:

            tanque1 = Estanque.objects.get(
                nombre=TANQUE_CRUDO
            )

            tanque2 = Estanque.objects.get(
                nombre=TANQUE_PURIFICADA
            )

        except Estanque.DoesNotExist as error:

            raise SystemExit(
                f"No se encontro el estanque: {error}"
            )

        InventarioBidones.objects.get_or_create(
            id=1
        )

        # ==============================================
        # 2. PREPARAR SENSORES DE HISTORIAL pH
        # ==============================================

        tipo_ph, _ = TipoSensor.objects.get_or_create(
            codigo="PH",
            defaults={
                "descripcion": "Sensor de pH"
            }
        )

        tipo_otro, _ = TipoSensor.objects.get_or_create(
            codigo="OTRO",
            defaults={
                "descripcion": "Otros sensores"
            }
        )

        sensores_auxiliares = [
            {
                "codigo": "PH_RAW_FILTRADO",
                "tipo": tipo_otro,
                "unidad": "ADC"
            },
            {
                "codigo": "PH_ESTIMADO",
                "tipo": tipo_ph,
                "unidad": "pH"
            }
        ]

        for configuracion in sensores_auxiliares:

            sensor, creado = Sensor.objects.get_or_create(
                codigo=configuracion["codigo"],
                defaults={
                    "tipo": configuracion["tipo"],
                    "estanque": tanque2,
                    "unidad": configuracion["unidad"],
                    "activo": True
                }
            )

            if creado:

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Sensor creado: {sensor.codigo}"
                    )
                )

        # ==============================================
        # 3. VARIABLES DE CONTROL
        # ==============================================

        ir_anterior = None

        ultimo_evento_ir = 0.0

        ultima_lectura_historial = {}

        # ==============================================
        # 4. REGISTRO DE HISTORIAL
        # ==============================================

        def guardar_historial(
            sensor_codigo,
            valor,
            forzar=False
        ):

            ahora = time.monotonic()

            anterior = ultima_lectura_historial.get(
                sensor_codigo,
                0.0
            )

            if (
                not forzar
                and ahora - anterior < INTERVALO_HISTORIAL_SEG
            ):

                return

            lectura = registrar_lectura(
                sensor_codigo,
                Decimal(str(valor))
            )

            if lectura is not None:

                ultima_lectura_historial[sensor_codigo] = ahora

                self.stdout.write(
                    self.style.SUCCESS(
                        f"HISTORIAL | {sensor_codigo} = {valor}"
                    )
                )

        # ==============================================
        # 5. ACTUALIZAR INVENTARIO
        # ==============================================

        def aplicar_bidones(cantidad, origen):

            if cantidad <= 0:
                return

            with transaction.atomic():

                inventario = (
                    InventarioBidones.objects
                    .select_for_update()
                    .get(id=1)
                )

                modo = inventario.modo_pendiente

                tipo = inventario.tipo_pendiente

                if modo not in ("IN", "OUT"):

                    inventario.ultima_accion = (
                        f"{origen}: {cantidad} sin modo"
                    )

                    inventario.save(
                        update_fields=[
                            "ultima_accion",
                            "updated_at"
                        ]
                    )

                    self.stdout.write(
                        self.style.WARNING(
                            "IR detectado sin modo IN/OUT"
                        )
                    )

                    return

                if tipo not in ("L10", "L20"):

                    self.stdout.write(
                        self.style.ERROR(
                            f"Tipo invalido: {tipo}"
                        )
                    )

                    return

                if tipo == "L10":

                    if modo == "IN":

                        inventario.stock_10 += cantidad

                    else:

                        inventario.stock_10 = max(
                            0,
                            inventario.stock_10 - cantidad
                        )

                elif tipo == "L20":

                    if modo == "IN":

                        inventario.stock_20 += cantidad

                    else:

                        inventario.stock_20 = max(
                            0,
                            inventario.stock_20 - cantidad
                        )

                inventario.ultima_accion = (
                    f"{origen} {modo}/{tipo} "
                    f"cantidad={cantidad}"
                )

                inventario.save(
                    update_fields=[
                        "stock_10",
                        "stock_20",
                        "ultima_accion",
                        "updated_at"
                    ]
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        "INVENTARIO ACTUALIZADO | "
                        f"{modo}/{tipo} | "
                        f"10L={inventario.stock_10} | "
                        f"20L={inventario.stock_20}"
                    )
                )

        # ==============================================
        # 5.5. PROCESAR CONTADOR ACUMULATIVO DEL ESP32
        # ==============================================

        def procesar_contador_ir(contador_actual):

            if contador_actual < 0:
                raise ValueError("Contador IR negativo")

            maximo = 9223372036854775807

            if contador_actual > maximo:
                raise ValueError("Contador IR fuera de rango")

            with transaction.atomic():

                inventario = (
                    InventarioBidones.objects
                    .select_for_update()
                    .get(id=1)
                )

                contador_anterior = inventario.ultimo_contador_esp

                # Primera sincronización: no modificar stock.
                if contador_anterior is None:

                    inventario.ultimo_contador_esp = contador_actual
                    inventario.ultima_accion = (
                        f"IR sincronizado. Referencia inicial={contador_actual}"
                    )

                    inventario.save(
                        update_fields=[
                            "ultimo_contador_esp",
                            "ultima_accion",
                            "updated_at"
                        ]
                    )

                    self.stdout.write(
                        self.style.WARNING(
                            f"IR: contador inicial sincronizado={contador_actual}"
                        )
                    )

                    return 0

                # Detectar reinicio del contador ESP32.
                if contador_actual < contador_anterior:

                    inventario.ultimo_contador_esp = contador_actual
                    inventario.ultima_accion = (
                        f"IR reiniciado: {contador_anterior} -> {contador_actual}"
                    )

                    inventario.save(
                        update_fields=[
                            "ultimo_contador_esp",
                            "ultima_accion",
                            "updated_at"
                        ]
                    )

                    self.stdout.write(
                        self.style.WARNING(
                            "IR: reinicio detectado. "
                            "Nueva referencia sincronizada sin modificar stock."
                        )
                    )

                    return 0

                # Calcular nuevas detecciones.
                cantidad = contador_actual - contador_anterior

                if cantidad == 0:
                    return 0

                modo = inventario.modo_pendiente
                tipo = inventario.tipo_pendiente

                # Guardar el contador aunque no exista movimiento válido.
                if modo not in ("IN", "OUT"):

                    inventario.ultimo_contador_esp = contador_actual
                    inventario.ultima_accion = (
                        f"IR: {cantidad} detecciones sin modo"
                    )

                    inventario.save(
                        update_fields=[
                            "ultimo_contador_esp",
                            "ultima_accion",
                            "updated_at"
                        ]
                    )

                    self.stdout.write(
                        self.style.WARNING(
                            f"IR: {cantidad} bidones detectados sin modo IN/OUT"
                        )
                    )

                    return cantidad

                if tipo not in ("L10", "L20"):

                    inventario.ultimo_contador_esp = contador_actual
                    inventario.ultima_accion = (
                        f"IR: {cantidad} detecciones con tipo inválido"
                    )

                    inventario.save(
                        update_fields=[
                            "ultimo_contador_esp",
                            "ultima_accion",
                            "updated_at"
                        ]
                    )

                    self.stdout.write(
                        self.style.ERROR(
                            f"IR: tipo de bidón inválido: {tipo}"
                        )
                    )

                    return cantidad

                # Aplicar movimiento al inventario.
                if tipo == "L10":

                    if modo == "IN":
                        inventario.stock_10 += cantidad
                    else:
                        inventario.stock_10 = max(
                            0,
                            inventario.stock_10 - cantidad
                        )

                elif tipo == "L20":

                    if modo == "IN":
                        inventario.stock_20 += cantidad
                    else:
                        inventario.stock_20 = max(
                            0,
                            inventario.stock_20 - cantidad
                        )

                # Persistir contador y stock en una misma transacción.
                inventario.ultimo_contador_esp = contador_actual

                inventario.ultima_accion = (
                    f"IR {modo}/{tipo} cantidad={cantidad}"
                )

                inventario.save(
                    update_fields=[
                        "stock_10",
                        "stock_20",
                        "ultimo_contador_esp",
                        "ultima_accion",
                        "updated_at"
                    ]
                )

                self.stdout.write(
                    self.style.SUCCESS(
                        "CONTADOR IR PROCESADO | "
                        f"Detectados={cantidad} | "
                        f"Contador={contador_actual} | "
                        f"10L={inventario.stock_10} | "
                        f"20L={inventario.stock_20}"
                    )
                )

                return cantidad

        # ==============================================
        # 6. CONEXION MQTT
        # ==============================================

        def on_connect(client, userdata, flags, rc, properties):

            if rc == 0:

                self.stdout.write(
                    self.style.SUCCESS(
                        "MQTT CONECTADO rc=0"
                    )
                )

                client.subscribe(topic)

                self.stdout.write(
                    f"Suscrito a {topic}"
                )

            else:

                self.stdout.write(
                    self.style.ERROR(
                        f"Error MQTT rc={rc}"
                    )
                )

        # ==============================================
        # 7. RECEPCION DE MENSAJES
        # ==============================================

        def on_message(client, userdata, msg):

            nonlocal ir_anterior
            nonlocal ultimo_evento_ir

            if msg.retain:
                self.stdout.write("Mensaje retenido omitido al suscribirse.")
                return
            close_old_connections()

            try:

                # ======================================
                # 7.1. LEER JSON
                # ======================================

                try:

                    data = json.loads(
                        msg.payload.decode("utf-8")
                    )

                    if not isinstance(data, dict):

                        raise ValueError(
                            "El JSON no es un objeto"
                        )

                except (ValueError, UnicodeDecodeError) as error:

                    self.stdout.write(
                        self.style.ERROR(
                            f"JSON invalido: {error}"
                        )
                    )

                    return

                now = timezone.now()

                # ======================================
                # 7.2. SENSOR DE NIVEL
                # ======================================

                nivel_pct = data.get("nivel_pct")

                if nivel_pct is not None:

                    try:

                        pct_num = validar_numero(
                            nivel_pct,
                            "Nivel"
                        )

                        if not 0 <= pct_num <= 100:

                            raise ValueError(
                                "Porcentaje fuera de rango"
                            )

                        capacidad = float(
                            tanque1.capacidad_litros or 0
                        )

                        if capacidad <= 0:

                            raise ValueError(
                                "Capacidad invalida"
                            )

                        nivel_litros = (
                            capacidad * pct_num / 100.0
                        )

                        tanque1.nivel_agua = round(
                            nivel_litros,
                            2
                        )

                        tanque1.estado = estado_por_pct(
                            pct_num
                        )

                        tanque1.updated_at = now

                        tanque1.save(
                            update_fields=[
                                "nivel_agua",
                                "estado",
                                "updated_at"
                            ]
                        )

                        guardar_historial(
                            "NIVEL",
                            pct_num
                        )

                    except (ValueError, TypeError) as error:

                        self.stdout.write(
                            self.style.WARNING(
                                f"Nivel invalido: {error}"
                            )
                        )

                # ======================================
                # 7.3. SENSOR pH RAW ORIGINAL
                # Y RAW FILTRADO
                # ======================================

                ph_raw_original = data.get(
                    "ph_raw"
                )

                ph_raw_filtrado = data.get(
                    "ph_raw_filtrado"
                )

                # Compatibilidad con firmware anterior.

                if ph_raw_original is None:

                    ph_raw_original = ph_raw_filtrado

                if ph_raw_filtrado is None:

                    ph_raw_filtrado = ph_raw_original

                try:

                    raw_original = validar_raw(
                        ph_raw_original,
                        "PH RAW original"
                    )

                    raw_filtrado = validar_raw(
                        ph_raw_filtrado,
                        "PH RAW filtrado"
                    )

                    campos_raw = []

                    # ----------------------------------
                    # RAW ORIGINAL
                    # ----------------------------------

                    if raw_original is not None:

                        tanque2.ph_raw = raw_original

                        campos_raw.append(
                            "ph_raw"
                        )

                        guardar_historial(
                            "PH_RAW",
                            raw_original
                        )

                    # ----------------------------------
                    # RAW FILTRADO
                    # ----------------------------------

                    if raw_filtrado is not None:

                        tanque2.ph_raw_filtrado = raw_filtrado

                        campos_raw.append(
                            "ph_raw_filtrado"
                        )

                        guardar_historial(
                            "PH_RAW_FILTRADO",
                            raw_filtrado
                        )

                    if campos_raw:

                        tanque2.updated_at = now

                        campos_raw.append(
                            "updated_at"
                        )

                        tanque2.save(
                            update_fields=campos_raw
                        )

                except (ValueError, TypeError) as error:

                    self.stdout.write(
                        self.style.WARNING(
                            f"PH RAW invalido: {error}"
                        )
                    )

                # ======================================
                # 7.4. pH ESTIMADO Y CALIBRADO
                # ======================================

                ph = data.get(
                    "ph_estimado"
                )

                # Compatibilidad con firmware anterior.

                if ph is None:

                    ph = data.get("ph")

                ph_calibrado_recibido = data.get(
                    "ph_calibrado",
                    False
                )

                esta_calibrado = (
                    ph_calibrado_recibido is True
                )

                if ph is not None:

                    try:

                        valor_ph = validar_numero(
                            ph,
                            "pH"
                        )

                        if not 0 <= valor_ph <= 14:

                            raise ValueError(
                                "pH fuera de rango"
                            )

                        # ----------------------------------
                        # GUARDAR pH ESTIMADO
                        # ----------------------------------

                        tanque2.ph_estimado = round(
                            valor_ph,
                            2
                        )

                        tanque2.ph_calibrado = esta_calibrado

                        guardar_historial(
                            "PH_ESTIMADO",
                            valor_ph
                        )

                        # ----------------------------------
                        # pH CALIBRADO
                        # ----------------------------------

                        if esta_calibrado:

                            tanque2.ph_actual = round(
                                valor_ph,
                                2
                            )

                            tanque2.estado = estado_por_ph(
                                valor_ph
                            )

                            guardar_historial(
                                "PH",
                                valor_ph
                            )

                        else:

                            # No presentar una estimacion
                            # como una medicion calibrada.

                            tanque2.ph_actual = None

                            tanque2.estado = "PH_PENDIENTE"

                        tanque2.updated_at = now

                        tanque2.save(
                            update_fields=[
                                "ph_estimado",
                                "ph_actual",
                                "ph_calibrado",
                                "estado",
                                "updated_at"
                            ]
                        )

                    except (ValueError, TypeError) as error:

                        self.stdout.write(
                            self.style.WARNING(
                                f"pH invalido: {error}"
                            )
                        )

                else:

                    tanque2.ph_estimado = None

                    if not esta_calibrado:

                        tanque2.ph_actual = None

                        tanque2.ph_calibrado = False

                        tanque2.estado = "PH_PENDIENTE"

                    tanque2.updated_at = now

                    tanque2.save(
                        update_fields=[
                            "ph_estimado",
                            "ph_actual",
                            "ph_calibrado",
                            "estado",
                            "updated_at"
                        ]
                    )

               
                # ======================================
                # 7.5. SENSOR INFRARROJO
                # ======================================

                contador_ir = data.get("contador_ir")

                # NUEVO SISTEMA: CONTADOR ACUMULATIVO ESP32
                if contador_ir is not None:

                    try:

                        if (
                            isinstance(contador_ir, bool)
                            or not isinstance(contador_ir, int)
                        ):
                            raise ValueError(
                                "contador_ir debe ser un entero"
                            )

                        cantidad_nueva = procesar_contador_ir(
                            contador_ir
                        )

                        if cantidad_nueva > 0:

                            guardar_historial(
                                "CONTADOR",
                                cantidad_nueva,
                                forzar=True
                            )

                    except (ValueError, TypeError) as error:

                        self.stdout.write(
                            self.style.ERROR(
                                f"CONTADOR IR inválido: {error}"
                            )
                        )

                # SISTEMA ANTERIOR: COMPATIBILIDAD CON FIRMWARE ACTUAL
                else:

                    ir = data.get("ir")

                    if ir is not None:

                        try:

                            ir_num = validar_numero(
                                ir,
                                "IR"
                            )

                            if not ir_num.is_integer():
                                raise ValueError(
                                    "IR debe ser entero"
                                )

                            ir_actual = int(ir_num)

                            if ir_actual not in (0, 1):
                                raise ValueError(
                                    "IR debe ser 0 o 1"
                                )

                            if ir_anterior is None:

                                ir_anterior = ir_actual

                                self.stdout.write(
                                    f"IR inicializado: {ir_actual}"
                                )

                            else:

                                if (
                                    ir_anterior == 1
                                    and ir_actual == 0
                                ):

                                    tiempo_actual = time.monotonic()

                                    if (
                                        tiempo_actual - ultimo_evento_ir
                                        >= DEBOUNCE_IR
                                    ):

                                        ultimo_evento_ir = tiempo_actual

                                        self.stdout.write(
                                            self.style.SUCCESS(
                                                "IR: OBJETO DETECTADO"
                                            )
                                        )

                                        guardar_historial(
                                            "CONTADOR",
                                            1,
                                            forzar=True
                                        )

                                        aplicar_bidones(
                                            1,
                                            "IR"
                                        )

                                ir_anterior = ir_actual

                        except (ValueError, TypeError) as error:

                            self.stdout.write(
                                self.style.ERROR(
                                    f"IR inválido: {error}"
                                )
                            )


                # ======================================
                # 7.6. RESUMEN GENERAL
                # ======================================

                inventario_actual = (
                    InventarioBidones.objects.get(id=1)
                )

                self.stdout.write(
                    f"OK | "
                    f"{tanque1.nombre}: "
                    f"{tanque1.nivel_agua} L "
                    f"({tanque1.estado}) | "
                    f"{tanque2.nombre}: "
                    f"pH actual={tanque2.ph_actual} | "
                    f"pH estimado={tanque2.ph_estimado} | "
                    f"RAW={tanque2.ph_raw} | "
                    f"RAW filtrado={tanque2.ph_raw_filtrado} | "
                    f"Calibrado={tanque2.ph_calibrado} | "
                    f"INV: "
                    f"10L={inventario_actual.stock_10} "
                    f"20L={inventario_actual.stock_20} "
                    f"modo={inventario_actual.modo_pendiente}/"
                    f"{inventario_actual.tipo_pendiente}"
                )

            except Exception as error:

                self.stdout.write(
                    self.style.ERROR(
                        f"Error procesando MQTT: {error}"
                    )
                )

            finally:

                close_old_connections()

        # ==============================================
        # 8. INICIAR CLIENTE MQTT
        # ==============================================

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        username = os.getenv("MQTT_USERNAME")
        password = os.getenv("MQTT_PASSWORD")
        if bool(username) != bool(password):
            raise ValueError("Configure ambas credenciales MQTT.")
        ca_file = os.getenv("MQTT_CA_FILE")
        if ca_file:
            client.tls_set(ca_certs=ca_file)
        if username:
            client.username_pw_set(username, password)

        client.on_connect = on_connect

        client.on_message = on_message

        self.stdout.write(
            f"Conectando a MQTT {host}:{port} ..."
        )

        client.connect(
            host,
            port,
            60
        )

        client.loop_forever()
