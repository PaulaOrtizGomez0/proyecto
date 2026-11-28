
import json

from django.test import TestCase, Client
from django.urls import reverse

from cuentas.models import Usuario
from planta.models import InventarioBidones


class SeguridadInventarioAPITest(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin = Usuario.objects.create_user(
            username="admin_inv",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.ADMIN
        )

        cls.operario = Usuario.objects.create_user(
            username="operario_inv",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.OPERARIO
        )

        cls.gerente = Usuario.objects.create_user(
            username="gerente_inv",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.GERENTE
        )

    def setUp(self):

        self.url = reverse(
            "inventario_set_selection_api"
        )

        self.inv, _ = (
            InventarioBidones.objects
            .get_or_create(id=1)
        )

    def enviar(self, usuario, mode, tipo):

        self.client.force_login(usuario)

        return self.client.post(
            self.url,
            data=json.dumps({
                "mode": mode,
                "type": tipo
            }),
            content_type="application/json"
        )

    def test_anonimo_no_puede_modificar(self):

        respuesta = self.client.post(
            self.url,
            data='{"mode":"IN","type":"L10"}',
            content_type="application/json"
        )

        self.assertEqual(
            respuesta.status_code, 302
        )

    def test_operario_puede_seleccionar_entrada(self):

        respuesta = self.enviar(
            self.operario,
            "IN",
            "L20"
        )

        self.assertEqual(
            respuesta.status_code, 200
        )

        self.inv.refresh_from_db()

        self.assertEqual(
            self.inv.modo_pendiente,
            "IN"
        )

        self.assertEqual(
            self.inv.tipo_pendiente,
            "L20"
        )

    def test_admin_puede_seleccionar_salida(self):

        respuesta = self.enviar(
            self.admin,
            "OUT",
            "L10"
        )

        self.assertEqual(
            respuesta.status_code, 200
        )

    def test_gerente_no_puede_modificar(self):

        respuesta = self.enviar(
            self.gerente,
            "OUT",
            "L10"
        )

        self.assertEqual(
            respuesta.status_code, 403
        )

    def test_modo_invalido_rechazado(self):

        respuesta = self.enviar(
            self.operario,
            "INVALIDO",
            "L10"
        )

        self.assertEqual(
            respuesta.status_code, 400
        )

    def test_csrf_obligatorio(self):

        cliente = Client(
            enforce_csrf_checks=True
        )

        cliente.force_login(self.operario)

        respuesta = cliente.post(
            self.url,
            data='{"mode":"IN","type":"L10"}',
            content_type="application/json"
        )

        self.assertEqual(
            respuesta.status_code, 403
        )
