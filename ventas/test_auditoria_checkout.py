from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from auditoria.models import LogEvento
from clientes.models import Cliente, SectorEntrega
from inventario.models import Ubicacion, StockProducto, MovimientoStockProducto
from productos.models import Producto
from ventas.models import Pedido, DetallePedido


class AuditoriaCheckoutTests(TestCase):
    def setUp(self):
        self.sector = SectorEntrega.objects.create(nombre="Centro")
        self.producto = Producto.objects.create(
            nombre="Bidón de Agua 20 Litros", presentacion_litros=20, precio_lista=2000)
        bodega = Ubicacion.objects.create(codigo="BOD-TEST", nombre="Bodega", tipo="BODEGA")
        self.stock = StockProducto.objects.create(producto=self.producto, ubicacion=bodega, cantidad=20)
        self.url = reverse("ventas:checkout_publico")
        self.confirmacion = reverse("ventas:pedido_confirmacion")
        self.datos = {"nombre": "Cliente Prueba", "correo": "prueba@example.com",
                      "telefono": "+56 9 0000 0000", "sector_entrega": self.sector.pk,
                      "direccion": "Calle de Prueba 123", "forma_pago": "EFECTIVO",
                      "comentarios": "Prueba auditoría", "rut_numero": ""}

    def preparar(self, cantidad):
        session = self.client.session
        session["cart"] = {str(self.producto.pk): {"cantidad": cantidad}}
        session.save()
        self.client.get(self.url)

    def test_cantidades_invalidas_conservan_carrito(self):
        self.preparar(5)
        for accion in ("carrito_agregar", "carrito_actualizar"):
            url = reverse("ventas:" + accion, args=[self.producto.pk])
            for valor in ("", "texto", "0", "-2", "1.5"):
                with self.subTest(accion=accion, valor=valor):
                    self.client.post(url, {"cantidad": valor})
                    self.assertEqual(self.client.session["cart"][str(self.producto.pk)]["cantidad"], 5)

    def eventos(self):
        return LogEvento.objects.filter(modulo="VENTAS", descripcion__startswith="Nuevo pedido web ")

    def test_preparar_solicitud_no_crea_registros_comerciales(self):
        self.preparar(5)
        self.assertContains(self.client.post(self.url, self.datos), "Revisa tu solicitud")
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(DetallePedido.objects.exists())
        self.assertFalse(Cliente.objects.exists())
        self.assertFalse(self.eventos().exists())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 20)
        self.assertFalse(MovimientoStockProducto.objects.exists())

    def test_rechazo_no_registra_creacion(self):
        self.preparar(21)
        self.assertContains(self.client.post(self.url, self.datos), "Stock insuficiente")
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(self.eventos().exists())

    def test_reenvio_no_duplica_evento(self):
        self.preparar(5)
        for _ in range(2):
            self.assertContains(self.client.post(self.url, self.datos), "Abrir WhatsApp")
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(self.eventos().exists())

    def test_fallo_al_preparar_enlace_conserva_stock_y_datos(self):
        self.preparar(5)
        with patch("ventas.views.obtener_url_whatsapp", side_effect=ValueError("Fallo simulado")):
            response = self.client.post(self.url, self.datos)
        self.assertContains(response, "Fallo simulado")
        self.assertFalse(Pedido.objects.exists())
        self.assertFalse(DetallePedido.objects.exists())
        self.assertFalse(Cliente.objects.exists())
        self.assertFalse(self.eventos().exists())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 20)
        self.assertFalse(MovimientoStockProducto.objects.exists())
