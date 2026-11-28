
from django.test import TestCase
from clientes.models import SectorEntrega, Cliente


class ClienteModelTest(TestCase):

    def test_crear_cliente_basico_con_dv_automatico(self):

        sector = SectorEntrega.objects.create(
            nombre="Centro"
        )

        cliente = Cliente.objects.create(
            rut="12345678",
            nombre="Cliente Prueba",
            direccion="Calle Falsa 123",
            sector_entrega=sector,
        )

        cliente.refresh_from_db()

        self.assertEqual(
            cliente.nombre,
            "Cliente Prueba"
        )

        self.assertEqual(
            cliente.rut,
            "12345678"
        )

        self.assertEqual(
            cliente.dv,
            "5"
        )

        self.assertEqual(
            cliente.sector_entrega,
            sector
        )
