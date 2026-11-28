from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from inventario.models import Ubicacion, StockProducto
from productos.models import Producto, ComponenteProducto
from planta.models import InventarioBidones
from planta.services import obtener_stock_comercial_bidones


class StockComercialIRTests(TestCase):
    def setUp(self):
        self.bodega = Ubicacion.objects.create(codigo="BOD-IR", nombre="Bodega", tipo="BODEGA")
        self.producto = Producto.objects.create(nombre="Bidón 20", presentacion_litros=Decimal("20"), precio_lista=1000)
        self.inv = InventarioBidones.objects.create(pk=1, stock_10=19, stock_20=19)
        StockProducto.objects.create(producto=self.producto, ubicacion=self.bodega, cantidad=20)

    def test_stock_oficial_independiente_del_ir(self):
        self.assertEqual(obtener_stock_comercial_bidones()["stock_20"], 20)
        self.assertEqual(obtener_stock_comercial_bidones()["stock_10"], 0)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.stock_20, 19)

    def test_excluye_promociones(self):
        promo = Producto.objects.create(nombre="Pack", presentacion_litros=20, precio_lista=3000)
        ComponenteProducto.objects.create(producto=promo, componente=self.producto, cantidad=3)
        StockProducto.objects.create(producto=promo, ubicacion=self.bodega, cantidad=50)
        self.assertEqual(obtener_stock_comercial_bidones()["stock_20"], 20)

    def test_bodega_no_configurada(self):
        self.bodega.activo = False
        self.bodega.save()
        resultado = obtener_stock_comercial_bidones()
        self.assertIsNone(resultado["stock_20"])
        self.assertTrue(resultado["error"])

    def test_api_expone_ambas_fuentes(self):
        usuario = get_user_model().objects.create_user(username="admin_ir_stock", password="test-only", rol="ADMIN")
        self.client.force_login(usuario)
        respuesta = self.client.get(reverse("estado_estanques_api"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["stock_comercial"]["stock_20"], 20)
        self.assertEqual(respuesta.json()["inventario"]["stock_20"], 19)
