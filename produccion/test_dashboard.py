from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from produccion.models import LoteProduccion
from produccion.services import registrar_detalle_produccion, finalizar_lote
from productos.models import Producto
from inventario.models import Ubicacion


class DashboardProduccionTests(TestCase):
    def setUp(self):
        self.client.force_login(get_user_model().objects.create_user(username="dashboard_test", password="Test123456!", rol="ADMIN"))
        self.fecha = date(2026, 11, 26)
        self.url = reverse("plan_produccion_diaria")
        Ubicacion.objects.create(codigo="BOD-DASH", nombre="Bodega test", tipo="BODEGA")
        self.producto = Producto.objects.create(nombre="Bidón 20L", presentacion_litros=Decimal("20"), precio_lista=Decimal("5000"))

    def test_fecha_y_totales_finalizados(self):
        lote = LoteProduccion.objects.create(fecha=self.fecha, litros=Decimal("750"), estado="EN_PROCESO")
        registrar_detalle_produccion(lote=lote, producto=self.producto, cantidad=20)
        finalizar_lote(lote=lote)
        LoteProduccion.objects.create(fecha=date(2026, 11, 25), litros=Decimal("50"))
        response = self.client.get(self.url, {"fecha": self.fecha.isoformat()})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_lotes_hoy"], 1)
        self.assertEqual(response.context["lotes_finalizados_hoy"], 1)
        self.assertEqual(response.context["litros_envasados"], Decimal("400"))
        self.assertEqual(response.context["unidades_envasadas"], 20)

    def test_en_proceso_no_cuenta_como_finalizado(self):
        lote = LoteProduccion.objects.create(fecha=self.fecha, litros=Decimal("750"), estado="EN_PROCESO")
        registrar_detalle_produccion(lote=lote, producto=self.producto, cantidad=20)
        response = self.client.get(self.url, {"fecha": self.fecha.isoformat()})
        self.assertEqual(response.context["lotes_en_proceso_hoy"], 1)
        self.assertEqual(response.context["unidades_envasadas"], 0)

    def test_fecha_invalida(self):
        response = self.client.get(self.url, {"fecha": "invalida"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["fecha_error"])
