from datetime import date

from django.test import TestCase
from inventario.models import Ubicacion, StockProducto, MovimientoStockProducto
from productos.models import ComponenteProducto

from clientes.models import SectorEntrega, Cliente
from productos.models import CategoriaProducto, Producto
from ventas.models import Pedido, DetallePedido


class PedidoModelTest(TestCase):

    def test_calculo_total(self):

        sector = SectorEntrega.objects.create(
            nombre="Centro"
        )

        cliente = Cliente.objects.create(
            rut="12345678",
            nombre="Cliente Prueba",
            direccion="Calle Falsa 123",
            sector_entrega=sector
        )

        pedido = Pedido.objects.create(
            numero="P0001",
            cliente=cliente,
            sector_entrega=sector,
            fecha=date.today()
        )

        categoria = CategoriaProducto.objects.create(
            nombre="Bidones"
        )

        producto = Producto.objects.create(
            nombre="Bidon 20L",
            categoria=categoria,
            presentacion_litros=20,
            precio_lista=2000
        )

        DetallePedido.objects.create(
            pedido=pedido,
            producto=producto,
            cantidad=3,
            precio_unitario=2500
        )

        total = pedido.calcular_total()

        self.assertEqual(total, 7500)


class CheckoutPublicoTests(TestCase):
    def setUp(self):
        from django.urls import reverse
        self.sector = SectorEntrega.objects.create(nombre="Centro")
        self.producto = Producto.objects.create(
            nombre="Bidón de Agua 20 Litros", presentacion_litros=20,
            precio_lista=2000,
        )
        self.bodega = Ubicacion.objects.create(codigo="BOD-TEST", nombre="Bodega", tipo="BODEGA")
        self.stock = StockProducto.objects.create(producto=self.producto, ubicacion=self.bodega, cantidad=20)
        self.url = reverse("ventas:checkout_publico")
        self.confirmacion = reverse("ventas:pedido_confirmacion")
        self.datos = {
            "nombre": "Cliente Prueba", "correo": "prueba@example.com",
            "telefono": "+56 9 0000 0000", "sector_entrega": self.sector.pk,
            "direccion": "Calle de Prueba 123", "forma_pago": "EFECTIVO",
            "comentarios": "Prueba", "rut_numero": "",
        }

    def test_checkout_registra_pedido_y_whatsapp(self):
        from urllib.parse import urlparse, parse_qs
        session = self.client.session
        session["cart"] = {str(self.producto.pk): {"cantidad": 5}}
        session.save()
        self.client.get(self.url)
        self.datos["checkout_token"] = self.client.session["checkout_token"]
        response = self.client.post(self.url, self.datos)
        self.assertRedirects(response, self.confirmacion)
        solicitud = self.client.session["checkout_whatsapp"]
        self.assertEqual(solicitud["items"][0]["cantidad"], 5)
        self.assertEqual(solicitud["total"], "10000.00")
        mensaje = parse_qs(urlparse(solicitud["whatsapp_url"]).query)["text"][0]
        self.assertIn("$10.000", mensaje)
        self.assertEqual(self.client.session["cart"], {})
        pedido = Pedido.objects.get()
        self.assertEqual(pedido.estado, "PENDIENTE")
        self.assertEqual(pedido.total, 10000)
        self.assertEqual(pedido.detalles.get().cantidad, 5)
        self.assertIn(pedido.numero, mensaje)
        self.assertEqual(mensaje.count("NUEVO PEDIDO"), 1)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 20)
        self.assertFalse(MovimientoStockProducto.objects.exists())
        self.assertEqual(Cliente.objects.count(), 1)

    def test_confirmacion_sin_solicitud_redirige(self):
        from django.urls import reverse
        self.assertRedirects(self.client.get(self.confirmacion),
                             reverse("productos:catalogo_publico"),
                             fetch_redirect_response=False)

    def test_checkout_vacio_no_prepara_solicitud(self):
        self.client.get(self.url)
        self.datos["checkout_token"] = self.client.session["checkout_token"]
        response = self.client.post(self.url, self.datos)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("checkout_whatsapp", self.client.session)
        self.assertFalse(Pedido.objects.exists())

    def preparar_carrito(self, productos):
        session = self.client.session
        session["cart"] = {str(p.pk): {"cantidad": c} for p, c in productos}
        session.save()
        self.client.get(self.url)
        self.datos["checkout_token"] = self.client.session["checkout_token"]

    def test_reenvio_no_duplica_pedido(self):
        self.preparar_carrito([(self.producto, 5)])
        self.assertRedirects(self.client.post(self.url, self.datos), self.confirmacion)
        self.assertRedirects(self.client.post(self.url, self.datos), self.confirmacion)
        self.assertEqual(Pedido.objects.count(), 1)

    def test_stock_insuficiente(self):
        self.preparar_carrito([(self.producto, 21)])
        response = self.client.post(self.url, self.datos)
        self.assertContains(response, "Stock insuficiente")
        self.assertFalse(Pedido.objects.exists())
        self.assertTrue(self.client.session["cart"])

    def test_promocion_y_producto_comparten_stock(self):
        promo = Producto.objects.create(nombre="Pack", presentacion_litros=60, precio_lista=3500)
        ComponenteProducto.objects.create(producto=promo, componente=self.producto, cantidad=3)
        self.preparar_carrito([(promo, 6), (self.producto, 3)])
        response = self.client.post(self.url, self.datos)
        self.assertContains(response, "Stock insuficiente")
        self.assertFalse(Pedido.objects.exists())


    def crear_compromiso(self, cantidad, estado="PENDIENTE", producto=None):
        cliente = Cliente.objects.create(nombre="Cliente previo", direccion="Calle ficticia", sector_entrega=self.sector, rut=None, dv="")
        pedido = Pedido.objects.create(numero="PREVIO", cliente=cliente, sector_entrega=self.sector, fecha=date.today(), estado=estado)
        DetallePedido.objects.create(pedido=pedido, producto=producto or self.producto, cantidad=cantidad, precio_unitario=2000)
        return pedido

    def test_pendiente_reduce_disponible_sin_descontar(self):
        self.crear_compromiso(10)
        self.preparar_carrito([(self.producto, 11)])
        self.assertContains(self.client.post(self.url, self.datos), "Disponible: 10")
        self.assertEqual(Pedido.objects.count(), 1)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 20)
        self.assertFalse(MovimientoStockProducto.objects.exists())

    def test_en_ruta_compromete_stock(self):
        self.crear_compromiso(10, estado="EN_RUTA")
        self.preparar_carrito([(self.producto, 11)])
        self.assertContains(self.client.post(self.url, self.datos), "Disponible: 10")
        self.assertEqual(Pedido.objects.count(), 1)

    def test_cancelado_libera_compromiso(self):
        self.crear_compromiso(10, estado="CANCELADO")
        self.preparar_carrito([(self.producto, 20)])
        self.assertRedirects(self.client.post(self.url, self.datos), self.confirmacion)
        self.assertEqual(Pedido.objects.count(), 2)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 20)

    def test_promocion_pendiente_compromete_componentes(self):
        promo = Producto.objects.create(nombre="Pack", presentacion_litros=60, precio_lista=3500)
        ComponenteProducto.objects.create(producto=promo, componente=self.producto, cantidad=3)
        self.crear_compromiso(4, producto=promo)
        self.preparar_carrito([(self.producto, 9)])
        self.assertContains(self.client.post(self.url, self.datos), "Disponible: 8")
        self.assertEqual(Pedido.objects.count(), 1)

    def test_entregado_no_compromete_stock_nuevamente(self):
        self.crear_compromiso(10, estado="ENTREGADO")
        self.preparar_carrito([(self.producto, 20)])
        self.assertRedirects(self.client.post(self.url, self.datos), self.confirmacion)
        self.assertEqual(Pedido.objects.count(), 2)
