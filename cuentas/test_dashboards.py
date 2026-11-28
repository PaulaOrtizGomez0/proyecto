from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from cuentas.models import Usuario
from inventario.models import Ubicacion
from planta.models import InventarioBidones
from produccion.models import LoteProduccion
from cuentas.views import litros_envasados


class DashboardTests(TestCase):
    def setUp(self):
        self.gerente = Usuario.objects.create_user(username="gerente_panel", rol="GERENTE")
        self.operario = Usuario.objects.create_user(username="operario_panel", rol="OPERARIO")
        Ubicacion.objects.create(codigo="B01", nombre="Central", tipo="BODEGA", activo=True)

    def test_gerente_contexto_completo(self):
        self.client.force_login(self.gerente)
        r = self.client.get(reverse("panel_gerente"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["ventas_mes"], "$0")
        self.assertEqual(r.context["produccion_mes"], Decimal("0"))
        self.assertEqual(r.context["pedidos_pendientes"], 0)
        self.assertEqual(r.context["clientes_activos"], 0)
        self.assertEqual(r.context["alertas_criticas"], 0)
        self.assertEqual(r.context["hoy"], timezone.localdate())

    def test_operario_ir_no_es_stock(self):
        InventarioBidones.objects.create(stock_10=20, stock_20=20, activo=True)
        self.client.force_login(self.operario)
        r = self.client.get(reverse("panel_operario"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["bidones_preparados"], 0)
        self.assertEqual(r.context["ir_10"], 20)
        self.assertEqual(r.context["ir_20"], 20)

    def test_litros_programados_no_son_envasados(self):
        lote = LoteProduccion.objects.create(fecha=timezone.localdate(), litros=750, estado="FINALIZADO")
        self.assertEqual(litros_envasados(LoteProduccion.objects.filter(pk=lote.pk)), Decimal("0"))

    def test_bodega_invalida_no_muestra_stock_falso(self):
        Ubicacion.objects.all().delete()
        self.client.force_login(self.operario)
        r = self.client.get(reverse("panel_operario"))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context["stock_error"])
        self.assertNotIn("bidones_preparados", r.context)
