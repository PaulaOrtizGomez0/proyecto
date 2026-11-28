from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from productos.models import Producto
from .models import (
    Insumo,
    Ubicacion,
    StockInsumo,
    MovimientoInventario,
    StockProducto,
    MovimientoStockProducto,
)


class InventarioMovimientosTests(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.usuario = Usuario.objects.create_user(
            username="admin_inventario",
            password="Test123456!",
            rol="ADMIN",
        )
        self.client.force_login(self.usuario)

        self.insumo = Insumo.objects.create(
            nombre="Bidon 20L",
            tipo_insumo="ENVASE",
            unidad="unidad",
            stock_min=Decimal("10.00"),
        )
        self.ubicacion = Ubicacion.objects.create(
            codigo="BOD-01",
            nombre="Bodega principal",
            tipo="BODEGA",
        )
        self.url_nuevo = reverse("inventario_movimiento_nuevo")
        self.url_historial = reverse("inventario_movimientos")
        self.url_insumos = reverse("inventario_insumos")

    def registrar_movimiento(self, tipo, cantidad, comentario="Prueba automatizada"):
        return self.client.post(
            self.url_nuevo,
            {
                "insumo": self.insumo.pk,
                "ubicacion": self.ubicacion.pk,
                "tipo_movimiento": tipo,
                "cantidad": str(cantidad),
                "comentario": comentario,
            },
        )

    def test_registrar_entrada(self):
        response = self.registrar_movimiento("ENTRADA", 20)
        self.assertEqual(response.status_code, 302)
        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )
        self.assertEqual(stock.cantidad, Decimal("20.00"))
        self.assertEqual(MovimientoInventario.objects.count(), 1)

    def test_registrar_salida(self):
        StockInsumo.objects.create(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
            cantidad=Decimal("20.00"),
        )
        response = self.registrar_movimiento("SALIDA", 5)
        self.assertEqual(response.status_code, 302)
        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )
        self.assertEqual(stock.cantidad, Decimal("15.00"))

    def test_rechazar_salida_con_stock_insuficiente(self):
        StockInsumo.objects.create(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
            cantidad=Decimal("3.00"),
        )
        response = self.registrar_movimiento("SALIDA", 10)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Stock insuficiente")
        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )
        self.assertEqual(stock.cantidad, Decimal("3.00"))
        self.assertEqual(MovimientoInventario.objects.count(), 0)

    def test_registrar_ajuste(self):
        StockInsumo.objects.create(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
            cantidad=Decimal("10.00"),
        )
        response = self.registrar_movimiento("AJUSTE", 30)
        self.assertEqual(response.status_code, 302)
        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )
        self.assertEqual(stock.cantidad, Decimal("30.00"))
        movimiento = MovimientoInventario.objects.get()
        self.assertEqual(movimiento.tipo_movimiento, "AJUSTE")
        self.assertIn("10.00 -> 30.00", movimiento.comentario)

    def test_rechazar_salida_sin_stock(self):
        response = self.registrar_movimiento("SALIDA", 5)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            StockInsumo.objects.filter(
                insumo=self.insumo,
                ubicacion=self.ubicacion,
            ).exists()
        )
        self.assertEqual(MovimientoInventario.objects.count(), 0)

    def test_historial_muestra_movimientos(self):
        self.registrar_movimiento("ENTRADA", 20)
        response = self.client.get(self.url_historial)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Entrada")
        self.assertEqual(response.context["movimientos"].count(), 1)

    def test_stock_total_suma_ubicaciones(self):
        otra_ubicacion = Ubicacion.objects.create(
            codigo="BOD-02",
            nombre="Bodega secundaria",
            tipo="BODEGA",
        )
        StockInsumo.objects.create(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
            cantidad=Decimal("8.00"),
        )
        StockInsumo.objects.create(
            insumo=self.insumo,
            ubicacion=otra_ubicacion,
            cantidad=Decimal("12.00"),
        )
        response = self.client.get(self.url_insumos)
        self.assertEqual(response.status_code, 200)
        insumo = response.context["insumos"].get(pk=self.insumo.pk)
        self.assertEqual(insumo.stock_total, Decimal("20.00"))


class InventarioProductosUITests(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.usuario = Usuario.objects.create_user(
            username="admin_productos",
            password="Test123456!",
            rol="ADMIN",
        )
        self.client.force_login(self.usuario)

        self.bodega = Ubicacion.objects.create(
            codigo="BOD-CENTRAL",
            nombre="Bodega central",
            tipo="BODEGA",
        )
        self.producto = Producto.objects.create(
            nombre="Bidón de Agua 20 Litros",
            presentacion_litros=Decimal("20.00"),
            precio_lista=Decimal("2000.00"),
        )

        self.url_dashboard = reverse("inventario_producto_dashboard")
        self.url_nuevo = reverse("inventario_producto_movimiento_nuevo")
        self.url_historial = reverse("inventario_producto_movimientos")

    def registrar(self, tipo, cantidad, comentario="Prueba"):
        return self.client.post(
            self.url_nuevo,
            {
                "producto": self.producto.pk,
                "tipo_movimiento": tipo,
                "cantidad": str(cantidad),
                "comentario": comentario,
            },
        )

    def test_dashboard_muestra_producto_sin_stock(self):
        response = self.client.get(self.url_dashboard)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bidón de Agua 20 Litros")
        self.assertEqual(response.context["total_unidades"], 0)

    def test_registrar_entrada_actualiza_stock_central(self):
        response = self.registrar("ENTRADA", 25, "Recepción de producción")
        self.assertEqual(response.status_code, 302)

        stock = StockProducto.objects.get(
            producto=self.producto,
            ubicacion=self.bodega,
        )
        self.assertEqual(stock.cantidad, 25)

        movimiento = MovimientoStockProducto.objects.get()
        self.assertEqual(movimiento.tipo_movimiento, "ENTRADA")
        self.assertEqual(movimiento.usuario, self.usuario)
        self.assertEqual(movimiento.ubicacion, self.bodega)

    def test_registrar_salida_actualiza_stock_central(self):
        StockProducto.objects.create(
            producto=self.producto,
            ubicacion=self.bodega,
            cantidad=20,
        )
        response = self.registrar("SALIDA", 7, "Merma justificada")
        self.assertEqual(response.status_code, 302)

        stock = StockProducto.objects.get(
            producto=self.producto,
            ubicacion=self.bodega,
        )
        self.assertEqual(stock.cantidad, 13)

    def test_rechazar_salida_si_no_hay_stock_suficiente(self):
        StockProducto.objects.create(
            producto=self.producto,
            ubicacion=self.bodega,
            cantidad=3,
        )
        response = self.registrar("SALIDA", 8)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Stock insuficiente")

        stock = StockProducto.objects.get(
            producto=self.producto,
            ubicacion=self.bodega,
        )
        self.assertEqual(stock.cantidad, 3)
        self.assertEqual(MovimientoStockProducto.objects.count(), 0)

    def test_historial_muestra_movimientos_de_productos(self):
        self.registrar("ENTRADA", 10)
        response = self.client.get(self.url_historial)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bidón de Agua 20 Litros")
        self.assertEqual(response.context["movimientos"].count(), 1)

    def test_gerente_puede_consultar_pero_no_registrar(self):
        Usuario = get_user_model()
        gerente = Usuario.objects.create_user(
            username="gerente_inventario",
            password="Test123456!",
            rol="GERENTE",
        )
        self.client.force_login(gerente)

        dashboard = self.client.get(self.url_dashboard)
        self.assertEqual(dashboard.status_code, 200)

        formulario = self.client.get(self.url_nuevo)
        self.assertIn(formulario.status_code, (403, 302))
