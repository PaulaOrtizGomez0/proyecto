from django.test import TestCase

from planta.models import Estanque
from sensores.models import TipoSensor, Sensor, ReglaControl, Alerta
from sensores.services import registrar_lectura


class IoTBackendTest(TestCase):

    def setUp(self):
        self.estanque = Estanque.objects.create(
            nombre="Estanque de prueba",
            tipo="CRUDO",
            capacidad_litros=1000,
            nivel_agua=200,
        )

        self.tipo = TipoSensor.objects.create(
            codigo="NIVEL",
            descripcion="Sensor de nivel",
        )

        self.sensor = Sensor.objects.create(
            tipo=self.tipo,
            estanque=self.estanque,
            codigo="NIVEL_1",
            unidad="cm",
            rango_min=10,
            rango_max=90,
            activo=True,
        )

        self.regla = ReglaControl.objects.create(
            nombre="Nivel alto",
            sensor=self.sensor,
            condicion="MAYOR",
            umbral=80,
            mensaje="Nivel alto detectado",
        )

    def test_registra_lectura_y_actualiza_estado(self):
        lectura = registrar_lectura("NIVEL_1", 50)

        self.assertIsNotNone(lectura)
        self.sensor.refresh_from_db()
        self.assertEqual(self.sensor.estado, "OK")

    def test_dispara_alerta_por_fuera_de_rango_y_por_regla(self):
        registrar_lectura("NIVEL_1", 95)

        self.sensor.refresh_from_db()
        self.assertEqual(self.sensor.estado, "FUERA_RANGO")
        self.assertEqual(
            Alerta.objects.filter(sensor=self.sensor, activa=True).count(),
            2,
        )

    def test_regla_de_monitoreo_no_requiere_actuador(self):
        registrar_lectura("NIVEL_1", 85)

        alerta = Alerta.objects.filter(
            sensor=self.sensor,
            regla=self.regla,
            activa=True,
        ).first()

        self.assertIsNotNone(alerta)
        self.assertEqual(alerta.mensaje, "Nivel alto detectado")

    def test_cierra_alerta_cuando_se_recupera_la_condicion(self):
        registrar_lectura("NIVEL_1", 85)
        registrar_lectura("NIVEL_1", 70)

        alerta = Alerta.objects.get(
            sensor=self.sensor,
            regla=self.regla,
        )

        self.assertFalse(alerta.activa)

    def test_regla_desactivada_no_genera_alerta(self):
        self.regla.activo = False
        self.regla.save(update_fields=["activo", "updated_at"])

        registrar_lectura("NIVEL_1", 85)

        self.assertFalse(
            Alerta.objects.filter(
                sensor=self.sensor,
                regla=self.regla,
                activa=True,
            ).exists()
        )
