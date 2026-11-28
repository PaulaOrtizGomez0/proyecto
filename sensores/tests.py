
from django.test import TestCase
from django.utils import timezone

from planta.models import Estanque
from sensores.models import (
    TipoSensor,
    Sensor,
    LecturaSensor
)


class SensorModelTest(TestCase):

    def test_ultima_lectura(self):

        estanque = Estanque.objects.create(
            nombre="Estanque Crudo",
            tipo="CRUDO",
            capacidad_litros=1000,
            nivel_agua=500
        )

        tipo = TipoSensor.objects.create(
            codigo="NIVEL",
            descripcion="Sensor de nivel"
        )

        sensor = Sensor.objects.create(
            tipo=tipo,
            estanque=estanque,
            codigo="SENS_NIVEL_1",
            unidad="cm"
        )

        lectura = LecturaSensor.objects.create(
            sensor=sensor,
            fecha_hora=timezone.now(),
            valor=100
        )

        ultima = sensor.ultima_lectura()

        self.assertIsNotNone(ultima)
        self.assertEqual(ultima.pk, lectura.pk)
