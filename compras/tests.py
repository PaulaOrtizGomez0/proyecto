from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas.models import Usuario
from proveedores.models import Proveedor

from inventario.models import (
    Ubicacion,
    Insumo,
    StockInsumo,
    MovimientoInventario,
)

from .models import (
    OrdenCompra,
    DetalleOrdenCompra,
)


class OrdenCompraTests(TestCase):

    def setUp(self):
        self.admin = Usuario.objects.create_user(
            username="admin_compras",
            password="Test123456",
            rol="ADMIN",
        )

        self.client.force_login(self.admin)

        self.proveedor = Proveedor.objects.create(
            nombre="Proveedor de prueba",
        )

        self.ubicacion = Ubicacion.objects.create(
            codigo="BOD-TEST",
            nombre="Bodega central de pruebas",
            tipo="BODEGA",
        )

        self.insumo = Insumo.objects.create(
            nombre="Bidón de prueba",
            tipo_insumo="ENVASE",
            unidad="unidad",
            stock_min=Decimal("10.00"),
        )

    def crear_orden(self):
        orden = OrdenCompra.objects.create(
            numero="OC-TEST-0001",
            proveedor=self.proveedor,
            ubicacion=self.ubicacion,
            fecha=timezone.localdate(),
            estado="PENDIENTE",
        )

        DetalleOrdenCompra.objects.create(
            orden_compra=orden,
            insumo=self.insumo,
            cantidad=Decimal("10.00"),
            costo_unitario=Decimal("1500.00"),
        )

        orden.total = orden.calcular_total()

        orden.save(
            update_fields=["total", "updated_at"]
        )

        return orden

    # =====================================================
    # 1. CREAR ORDEN SIN ACTUALIZAR STOCK
    # =====================================================

    def test_crear_orden_sin_actualizar_stock(self):
        url = reverse("compras_orden_nueva")

        datos = {
            "proveedor": self.proveedor.pk,
            "fecha": timezone.localdate().isoformat(),

            "detalles-TOTAL_FORMS": "1",
            "detalles-INITIAL_FORMS": "0",
            "detalles-MIN_NUM_FORMS": "1",
            "detalles-MAX_NUM_FORMS": "1000",

            "detalles-0-insumo": self.insumo.pk,
            "detalles-0-cantidad": "10",
            "detalles-0-costo_unitario": "1500",
        }

        response = self.client.post(url, datos)

        self.assertEqual(response.status_code, 302)

        orden = OrdenCompra.objects.get()

        self.assertEqual(
            orden.estado,
            "PENDIENTE",
        )

        self.assertEqual(
            orden.total,
            Decimal("15000.00"),
        )

        self.assertEqual(
            orden.detalles.count(),
            1,
        )

        # La ubicación debe asignarse automáticamente.
        self.assertEqual(
            orden.ubicacion_id,
            self.ubicacion.pk,
        )

        # Crear una orden no modifica las existencias.
        self.assertFalse(
            StockInsumo.objects.filter(
                insumo=self.insumo,
                ubicacion=self.ubicacion,
            ).exists()
        )

        # Tampoco debe generar movimientos.
        self.assertEqual(
            MovimientoInventario.objects.filter(
                insumo=self.insumo,
            ).count(),
            0,
        )

    # =====================================================
    # 2. RECEPCIONAR ORDEN Y ACTUALIZAR STOCK
    # =====================================================

    def test_recepcion_actualiza_stock(self):
        orden = self.crear_orden()

        url = reverse(
            "compras_orden_recepcionar",
            kwargs={"pk": orden.pk},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)

        orden.refresh_from_db()

        self.assertEqual(
            orden.estado,
            "RECEPCIONADA",
        )

        self.assertIsNotNone(
            orden.fecha_recepcion,
        )

        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )

        self.assertEqual(
            stock.cantidad,
            Decimal("10.00"),
        )

        movimiento = MovimientoInventario.objects.get(
            insumo=self.insumo,
            tipo_movimiento="ENTRADA",
        )

        self.assertEqual(
            movimiento.usuario_id,
            self.admin.pk,
        )

        self.assertEqual(
            movimiento.detalle_orden_compra_id,
            orden.detalles.get().pk,
        )

        self.assertEqual(
            movimiento.ubicacion_id,
            self.ubicacion.pk,
        )

        self.assertEqual(
            movimiento.cantidad,
            Decimal("10.00"),
        )

    # =====================================================
    # 3. EVITAR RECEPCIONES DUPLICADAS
    # =====================================================

    def test_no_permite_recepcion_duplicada(self):
        orden = self.crear_orden()

        url = reverse(
            "compras_orden_recepcionar",
            kwargs={"pk": orden.pk},
        )

        primera_respuesta = self.client.post(url)

        self.assertEqual(
            primera_respuesta.status_code,
            302,
        )

        segunda_respuesta = self.client.post(url)

        self.assertEqual(
            segunda_respuesta.status_code,
            302,
        )

        stock = StockInsumo.objects.get(
            insumo=self.insumo,
            ubicacion=self.ubicacion,
        )

        self.assertEqual(
            stock.cantidad,
            Decimal("10.00"),
        )

        self.assertEqual(
            MovimientoInventario.objects.filter(
                detalle_orden_compra__orden_compra=orden,
                tipo_movimiento="ENTRADA",
            ).count(),
            1,
        )

        orden.refresh_from_db()

        self.assertEqual(
            orden.estado,
            "RECEPCIONADA",
        )

    # =====================================================
    # 4. LISTADO DE ORDENES DE COMPRA
    # =====================================================

    def test_listado_de_ordenes(self):
        self.crear_orden()

        response = self.client.get(
            reverse("compras_ordenes")
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "OC-TEST-0001",
        )

    # =====================================================
    # 5. DETALLE DE ORDEN DE COMPRA
    # =====================================================

    def test_detalle_de_orden(self):
        orden = self.crear_orden()

        response = self.client.get(
            reverse(
                "compras_orden_detalle",
                kwargs={"pk": orden.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertContains(
            response,
            "Bidón de prueba",
        )

        self.assertContains(
            response,
            "Proveedor de prueba",
        )