from django.test import TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse
from clientes.models import Cliente, SectorEntrega
from productos.models import Producto
from inventario.models import Ubicacion, StockProducto, MovimientoStockProducto
from ventas.models import Pedido
from ventas.services import CartLine, crear_pedido_interno, cancelar_pedido
from django.core.exceptions import ValidationError, PermissionDenied
from decimal import Decimal

class GestionInternaTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(username="admin_test", rol="ADMIN")
        self.operario = get_user_model().objects.create_user(username="operario_test", rol="OPERARIO")
        self.conductor = get_user_model().objects.create_user(username="conductor_test", rol="CONDUCTOR")
        self.sector = SectorEntrega.objects.create(nombre="Centro")
        self.cliente = Cliente.objects.create(nombre="Prueba", direccion="Calle ficticia", sector_entrega=self.sector, rut=None, dv="")
        self.producto = Producto.objects.create(nombre="Bidón", presentacion_litros=20, precio_lista=2000)
        bodega = Ubicacion.objects.create(codigo="BOD", nombre="Bodega", tipo="BODEGA")
        self.stock = StockProducto.objects.create(producto=self.producto, ubicacion=bodega, cantidad=15)
    def crear(self, cantidad):
        return crear_pedido_interno(self.cliente, self.sector, "EFECTIVO", [CartLine(self.producto, cantidad, Decimal("1"))], self.admin)
    def test_interno_compromete_y_calcula_precio(self):
        pedido = self.crear(10)
        self.assertEqual(pedido.total, 20000)
        self.assertEqual(pedido.origen, "INTERNO")
        with self.assertRaises(ValidationError): self.crear(6)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad, 15)
        self.assertEqual(Pedido.objects.count(), 1)
        self.assertFalse(MovimientoStockProducto.objects.exists())
    def test_cancelar_libera(self):
        pedido = self.crear(10)
        cancelar_pedido(pedido.pk, self.admin)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "CANCELADO")
        self.crear(15)
        self.assertFalse(MovimientoStockProducto.objects.exists())
    def test_cancelacion_no_autorizada(self):
        pedido = self.crear(1)
        with self.assertRaises(PermissionDenied): cancelar_pedido(pedido.pk, self.operario)
    def test_no_cancelar_entregado(self):
        pedido = self.crear(1)
        Pedido.objects.filter(pk=pedido.pk).update(estado="ENTREGADO")
        with self.assertRaises(ValidationError): cancelar_pedido(pedido.pk, self.admin)
    def test_conductor_no_accede(self):
        self.client.force_login(self.conductor)
        self.assertEqual(self.client.get(reverse("ventas:ventas_pedidos")).status_code, 403)
    def test_admin_listado(self):
        self.client.force_login(self.admin)
        self.crear(1)
        self.assertContains(self.client.get(reverse("ventas:ventas_pedidos")), "Gestión de pedidos")
    def test_cancelacion_solo_post(self):
        self.client.force_login(self.admin)
        pedido = self.crear(1)
        self.assertEqual(self.client.get(reverse("ventas:pedido_cancelar", args=[pedido.pk])).status_code, 405)
        self.assertRedirects(self.client.post(reverse("ventas:pedido_cancelar", args=[pedido.pk])), reverse("ventas:pedido_detalle", args=[pedido.pk]))
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, "CANCELADO")
    def test_creacion_desde_formulario(self):
        self.client.force_login(self.operario)
        url = reverse("ventas:pedido_nuevo")
        self.assertEqual(self.client.get(url).status_code, 200)
        data = {"cliente": self.cliente.pk, "forma_pago":"EFECTIVO", "token":self.client.session["pedido_interno_token"], "form-TOTAL_FORMS":"1", "form-INITIAL_FORMS":"0", "form-0-producto": self.producto.pk, "form-0-cantidad":"2"}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Pedido.objects.get().total, 4000)
