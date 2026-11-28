
from datetime import date
from decimal import Decimal
from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from clientes.models import Cliente, SectorEntrega
from inventario.models import (
    Ubicacion,
    StockProducto,
    MovimientoStockProducto,
)
from logistica.models import (
    Vehiculo,
    RutaEntrega,
    RutaPedido,
)
from productos.models import (
    Producto,
    ComponenteProducto,
)
from ventas.models import Pedido, DetallePedido


Usuario = get_user_model()


class LogisticaInventarioTests(TestCase):

    def setUp(self):

        # -----------------------------------------
        # USUARIOS
        # -----------------------------------------

        self.admin = Usuario.objects.create_user(
            username="admin_logistica",
            password="Test123456!",
            rol="ADMIN",
        )

        self.conductor = Usuario.objects.create_user(
            username="conductor_01",
            password="Test123456!",
            rol="CONDUCTOR",
        )

        self.otro_conductor = Usuario.objects.create_user(
            username="conductor_02",
            password="Test123456!",
            rol="CONDUCTOR",
        )

        # -----------------------------------------
        # CLIENTE Y SECTOR
        # -----------------------------------------

        self.sector = SectorEntrega.objects.create(
            nombre="Centro"
        )

        self.cliente = Cliente.objects.create(
            rut="12345678",
            nombre="Cliente de prueba",
            direccion="Av. Principal 123",
            sector_entrega=self.sector,
        )

        # -----------------------------------------
        # VEHÍCULO
        # -----------------------------------------

        self.vehiculo = Vehiculo.objects.create(
            patente="ABCD12",
            marca_modelo="Camioneta de prueba",
            capacidad_carga_kg=1000,
        )

        # -----------------------------------------
        # BODEGA CENTRAL
        # -----------------------------------------

        self.bodega = Ubicacion.objects.create(
            codigo="BOD-CENTRAL",
            nombre="Bodega principal",
            tipo="BODEGA",
        )

        # -----------------------------------------
        # PRODUCTO
        # -----------------------------------------

        self.producto20 = Producto.objects.create(
            nombre="Bidón de Agua 20 Litros",
            presentacion_litros=Decimal("20"),
            precio_lista=Decimal("2000"),
        )

        self.stock20 = StockProducto.objects.create(
            producto=self.producto20,
            ubicacion=self.bodega,
            cantidad=10,
        )

        # -----------------------------------------
        # PEDIDO
        # -----------------------------------------

        self.pedido = self.crear_pedido(
            "PED-001",
            [
                (self.producto20, 2),
            ]
        )

    # =============================================
    # MÉTODOS AUXILIARES
    # =============================================

    def crear_pedido(self, numero, productos):

        pedido = Pedido.objects.create(
            numero=numero,
            cliente=self.cliente,
            sector_entrega=self.sector,
            fecha=date.today(),
            estado="PENDIENTE",
        )

        for producto, cantidad in productos:

            DetallePedido.objects.create(
                pedido=pedido,
                producto=producto,
                cantidad=cantidad,
                precio_unitario=producto.precio_lista,
            )

        return pedido

    def crear_ruta(
        self,
        pedido=None,
        estado="ASIGNADA",
        conductor=None,
    ):

        ruta = RutaEntrega.objects.create(
            fecha=date.today(),
            vehiculo=self.vehiculo,
            conductor=conductor or self.conductor,
            estado=estado,
        )

        if pedido:

            RutaPedido.objects.create(
                ruta=ruta,
                pedido=pedido,
            )

        return ruta

    def preparar_entrega(self, pedido=None):

        pedido = pedido or self.pedido

        pedido.estado = "EN_RUTA"

        pedido.save(
            update_fields=["estado"]
        )

        return self.crear_ruta(
            pedido=pedido,
            estado="EN_CAMINO",
        )

    def ejecutar_accion(self, ruta, accion, **extra):

        return self.client.post(
            reverse(
                "logistica_actualizar_estado",
                args=[ruta.pk]
            ),
            {
                "accion": accion,
                **extra,
            }
        )

    # =============================================
    # 1. CREAR RUTA Y ASIGNAR PEDIDOS
    # =============================================

    def test_crear_ruta_y_asignar_pedido(self):

        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("logistica_ruta_nueva"),
            {
                "fecha": date.today().isoformat(),
                "vehiculo": self.vehiculo.pk,
                "conductor": self.conductor.pk,
                "pedidos": [self.pedido.pk],
            }
        )

        self.assertEqual(response.status_code, 302)

        ruta = RutaEntrega.objects.get()

        self.assertEqual(ruta.estado, "ASIGNADA")

        self.assertEqual(
            ruta.ruta_pedidos.count(),
            1,
        )

        self.assertTrue(
            ruta.ruta_pedidos.filter(
                pedido=self.pedido
            ).exists()
        )

    # =============================================
    # 2. EVITAR ASIGNAR PEDIDOS DOS VECES
    # =============================================

    def test_no_mostrar_pedidos_ya_asignados(self):

        from logistica.forms import RutaEntregaForm

        self.crear_ruta(
            pedido=self.pedido
        )

        formulario = RutaEntregaForm()

        self.assertFalse(
            formulario.fields["pedidos"].queryset.filter(
                pk=self.pedido.pk
            ).exists()
        )

    # =============================================
    # 3. CARGAR E INICIAR RUTA
    # =============================================

    def test_transiciones_de_ruta(self):

        self.client.force_login(self.admin)

        ruta = self.crear_ruta(
            pedido=self.pedido
        )

        response = self.ejecutar_accion(
            ruta,
            "cargar"
        )

        self.assertEqual(response.status_code, 302)

        ruta.refresh_from_db()

        self.assertEqual(ruta.estado, "CARGADA")

        response = self.ejecutar_accion(
            ruta,
            "iniciar"
        )

        self.assertEqual(response.status_code, 302)

        ruta.refresh_from_db()
        self.pedido.refresh_from_db()

        self.assertEqual(ruta.estado, "EN_CAMINO")

        self.assertEqual(
            self.pedido.estado,
            "EN_RUTA"
        )

    # =============================================
    # 4. ENTREGA Y DESCUENTO DE INVENTARIO
    # =============================================

    def test_entrega_descuenta_stock_automaticamente(self):

        self.client.force_login(self.conductor)

        ruta = self.preparar_entrega()

        response = self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=self.pedido.pk,
        )

        self.assertEqual(response.status_code, 302)

        self.stock20.refresh_from_db()
        self.pedido.refresh_from_db()
        ruta.refresh_from_db()

        # Stock inicial: 10
        # Entrega: 2
        # Stock final: 8

        self.assertEqual(
            self.stock20.cantidad,
            8,
        )

        self.assertEqual(
            self.pedido.estado,
            "ENTREGADO",
        )

        self.assertEqual(
            ruta.estado,
            "ENTREGADA",
        )

        movimiento = MovimientoStockProducto.objects.get(
            pedido=self.pedido
        )

        self.assertEqual(
            movimiento.tipo_movimiento,
            "SALIDA",
        )

        self.assertEqual(
            movimiento.cantidad,
            2,
        )

    # =============================================
    # 5. DESCOMPONER PROMOCIONES
    # =============================================

    def test_entrega_descuenta_componentes_de_promocion(self):

        bidon10 = Producto.objects.create(
            nombre="Bidón de Agua 10 Litros",
            presentacion_litros=Decimal("10"),
            precio_lista=Decimal("1800"),
        )

        promocion = Producto.objects.create(
            nombre="Promoción 3 Bidones 10L",
            presentacion_litros=Decimal("30"),
            precio_lista=Decimal("4500"),
        )

        ComponenteProducto.objects.create(
            producto=promocion,
            componente=bidon10,
            cantidad=3,
        )

        stock = StockProducto.objects.create(
            producto=bidon10,
            ubicacion=self.bodega,
            cantidad=10,
        )

        pedido = self.crear_pedido(
            "PED-PROMO",
            [
                (promocion, 2),
            ]
        )

        ruta = self.preparar_entrega(pedido)

        self.client.force_login(self.conductor)

        response = self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=pedido.pk,
        )

        self.assertEqual(response.status_code, 302)

        stock.refresh_from_db()

        # 2 promociones x 3 bidones = 6 bidones físicos.

        self.assertEqual(
            stock.cantidad,
            4,
        )

        movimiento = MovimientoStockProducto.objects.get(
            pedido=pedido
        )

        self.assertEqual(
            movimiento.producto,
            bidon10,
        )

        self.assertEqual(
            movimiento.cantidad,
            6,
        )

        self.assertFalse(
            MovimientoStockProducto.objects.filter(
                pedido=pedido,
                producto=promocion,
            ).exists()
        )

    # =============================================
    # 6. RECHAZAR ENTREGA SIN STOCK
    # =============================================

    def test_no_entregar_si_no_hay_stock_suficiente(self):

        self.stock20.cantidad = 1

        self.stock20.save(
            update_fields=["cantidad"]
        )

        ruta = self.preparar_entrega()

        self.client.force_login(self.conductor)

        response = self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=self.pedido.pk,
        )

        self.assertEqual(response.status_code, 302)

        self.stock20.refresh_from_db()
        self.pedido.refresh_from_db()
        ruta.refresh_from_db()

        self.assertEqual(
            self.stock20.cantidad,
            1,
        )

        self.assertEqual(
            self.pedido.estado,
            "EN_RUTA",
        )

        self.assertEqual(
            ruta.estado,
            "EN_CAMINO",
        )

        self.assertEqual(
            MovimientoStockProducto.objects.count(),
            0,
        )

    # =============================================
    # 7. REVERSIÓN SI UN PRODUCTO NO TIENE STOCK
    # =============================================

    def test_entrega_multiple_es_atomica(self):

        bidon10 = Producto.objects.create(
            nombre="Bidón 10 Litros",
            presentacion_litros=Decimal("10"),
            precio_lista=Decimal("1800"),
        )

        StockProducto.objects.create(
            producto=bidon10,
            ubicacion=self.bodega,
            cantidad=0,
        )

        pedido = self.crear_pedido(
            "PED-MULTIPLE",
            [
                (self.producto20, 2),
                (bidon10, 1),
            ]
        )

        ruta = self.preparar_entrega(pedido)

        self.client.force_login(self.conductor)

        response = self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=pedido.pk,
        )

        self.assertEqual(response.status_code, 302)

        self.stock20.refresh_from_db()
        pedido.refresh_from_db()

        # El primer producto tampoco debe descontarse.

        self.assertEqual(
            self.stock20.cantidad,
            10,
        )

        self.assertEqual(
            pedido.estado,
            "EN_RUTA",
        )

        self.assertEqual(
            MovimientoStockProducto.objects.filter(
                pedido=pedido
            ).count(),
            0,
        )

    # =============================================
    # 8. EVITAR DESCUENTOS DUPLICADOS
    # =============================================

    def test_no_descontar_dos_veces_el_mismo_pedido(self):

        self.client.force_login(self.conductor)

        ruta = self.preparar_entrega()

        self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=self.pedido.pk,
        )

        # Intentar repetir la entrega.

        self.ejecutar_accion(
            ruta,
            "entregar",
            pedido_id=self.pedido.pk,
        )

        self.stock20.refresh_from_db()

        self.assertEqual(
            self.stock20.cantidad,
            8,
        )

        self.assertEqual(
            MovimientoStockProducto.objects.filter(
                pedido=self.pedido,
                tipo_movimiento="SALIDA",
            ).count(),
            1,
        )

    # =============================================
    # 9. RESTRICCIÓN DE CONDUCTORES
    # =============================================

    def test_conductor_no_puede_modificar_ruta_ajena(self):

        ruta = self.crear_ruta(
            pedido=self.pedido,
            conductor=self.conductor,
        )

        self.client.force_login(self.otro_conductor)

        response = self.ejecutar_accion(
            ruta,
            "cargar",
        )

        self.assertEqual(
            response.status_code,
            403,
        )

        ruta.refresh_from_db()

        self.assertEqual(
            ruta.estado,
            "ASIGNADA",
        )

    
def test_pedido_no_puede_asignarse_a_dos_rutas(self):

    self.crear_ruta(pedido=self.pedido)

    segunda_ruta = RutaEntrega.objects.create(
        fecha=date.today(),
        vehiculo=self.vehiculo,
        conductor=self.conductor,
        estado="ASIGNADA"
    )

    with self.assertRaises(IntegrityError):
        with transaction.atomic():
            RutaPedido.objects.create(
                ruta=segunda_ruta,
                pedido=self.pedido
            )

    self.assertEqual(
        RutaPedido.objects.filter(
            pedido=self.pedido
        ).count(),
        1
    )
