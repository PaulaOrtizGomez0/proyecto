
# produccion/tests.py

from decimal import Decimal
from datetime import date

from django.test import TestCase
from django.core.exceptions import ValidationError

from inventario.models import (
    Insumo,
    Ubicacion,
    StockInsumo,
    MovimientoInventario,
    StockProducto,
    MovimientoStockProducto,
)

from productos.models import Producto

from produccion.models import (
    LoteProduccion,
    ConsumoInsumoProduccion,
    DetalleProduccion,
)

from produccion.services import (
    registrar_consumo,
    registrar_detalle_produccion,
    finalizar_lote,
)


# =====================================================
# 1. PRUEBAS DE CONSUMO DE INSUMOS
# =====================================================

class ConsumoProduccionTests(TestCase):

    def setUp(self):

        self.ubicacion = Ubicacion.objects.create(
            codigo="BOD-TEST",
            nombre="Bodega de pruebas",
            tipo="BODEGA",
        )

        self.insumo = Insumo.objects.create(
            nombre="Insumo de prueba",
            tipo_insumo="OTRO",
            unidad="unidad",
            stock_min=Decimal("5.00"),
        )

        self.stock = StockInsumo.objects.create(
            ubicacion=self.ubicacion,
            insumo=self.insumo,
            cantidad=Decimal("20.00"),
        )

        self.lote = LoteProduccion.objects.create(
            fecha=date.today(),
            litros=Decimal("100.00"),
            estado="EN_PROCESO",
        )

    def test_registrar_consumo_actualiza_inventario(self):

        consumo = registrar_consumo(
            lote=self.lote,
            insumo=self.insumo,
            ubicacion=self.ubicacion,
            cantidad=Decimal("5.00"),
            observaciones="Prueba de producción",
        )

        self.stock.refresh_from_db()

        self.assertEqual(
            self.stock.cantidad,
            Decimal("15.00"),
        )

        self.assertEqual(
            consumo.cantidad,
            Decimal("5.00"),
        )

        self.assertEqual(
            consumo.movimiento.tipo_movimiento,
            "SALIDA",
        )

        self.assertEqual(
            ConsumoInsumoProduccion.objects.count(),
            1,
        )

        self.assertEqual(
            MovimientoInventario.objects.count(),
            1,
        )

    def test_rechazar_consumo_superior_al_stock(self):

        with self.assertRaises(ValidationError):

            registrar_consumo(
                lote=self.lote,
                insumo=self.insumo,
                ubicacion=self.ubicacion,
                cantidad=Decimal("25.00"),
            )

        self.stock.refresh_from_db()

        self.assertEqual(
            self.stock.cantidad,
            Decimal("20.00"),
        )

        self.assertEqual(
            MovimientoInventario.objects.count(),
            0,
        )

        self.assertEqual(
            ConsumoInsumoProduccion.objects.count(),
            0,
        )

    def test_rechazar_consumo_en_lote_pendiente(self):

        self.lote.estado = "PENDIENTE"
        self.lote.save()

        with self.assertRaises(ValidationError):

            registrar_consumo(
                lote=self.lote,
                insumo=self.insumo,
                ubicacion=self.ubicacion,
                cantidad=Decimal("5.00"),
            )

        self.stock.refresh_from_db()

        self.assertEqual(
            self.stock.cantidad,
            Decimal("20.00"),
        )

    def test_rechazar_consumo_cero(self):

        with self.assertRaises(ValidationError):

            registrar_consumo(
                lote=self.lote,
                insumo=self.insumo,
                ubicacion=self.ubicacion,
                cantidad=Decimal("0"),
            )

        self.assertEqual(
            MovimientoInventario.objects.count(),
            0,
        )

    def test_rechazar_consumo_sin_stock_registrado(self):

        StockInsumo.objects.filter(
            pk=self.stock.pk
        ).delete()

        with self.assertRaises(ValidationError):

            registrar_consumo(
                lote=self.lote,
                insumo=self.insumo,
                ubicacion=self.ubicacion,
                cantidad=Decimal("2.00"),
            )

        self.assertEqual(
            ConsumoInsumoProduccion.objects.count(),
            0,
        )


# =====================================================
# 2. PRUEBAS DE INTEGRACIÓN PRODUCCIÓN - INVENTARIO
# =====================================================

class IntegracionProduccionInventarioTests(TestCase):

    def setUp(self):

        self.bodega = Ubicacion.objects.create(
            codigo="BOD-PROD",
            nombre="Bodega central de producción",
            tipo="BODEGA",
        )

        self.producto = Producto.objects.create(
            nombre="Bidón 20 litros",
            presentacion_litros=Decimal("20.00"),
            precio_lista=Decimal("5000.00"),
        )

        self.lote = LoteProduccion.objects.create(
            fecha=date.today(),
            litros=Decimal("1000.00"),
            estado="EN_PROCESO",
        )

    # -------------------------------------------------
    # 2.1 Registrar productos sin modificar el stock
    # -------------------------------------------------

    def test_registrar_producto_no_modifica_stock(self):

        detalle = registrar_detalle_produccion(
            lote=self.lote,
            producto=self.producto,
            cantidad=35,
        )

        self.assertEqual(
            detalle.cantidad,
            35,
        )

        self.assertEqual(
            DetalleProduccion.objects.filter(
                lote=self.lote,
                producto=self.producto,
            ).count(),
            1,
        )

        self.assertFalse(
            StockProducto.objects.filter(
                producto=self.producto,
                ubicacion=self.bodega,
            ).exists()
        )

        self.assertEqual(
            MovimientoStockProducto.objects.count(),
            0,
        )

    # -------------------------------------------------
    # 2.2 Actualizar el detalle existente
    # -------------------------------------------------

    def test_registrar_producto_actualiza_detalle_existente(self):

        registrar_detalle_produccion(
            lote=self.lote,
            producto=self.producto,
            cantidad=20,
        )

        registrar_detalle_produccion(
            lote=self.lote,
            producto=self.producto,
            cantidad=35,
        )

        self.assertEqual(
            DetalleProduccion.objects.filter(
                lote=self.lote,
                producto=self.producto,
            ).count(),
            1,
        )

        detalle = DetalleProduccion.objects.get(
            lote=self.lote,
            producto=self.producto,
        )

        self.assertEqual(
            detalle.cantidad,
            35,
        )

    # -------------------------------------------------
    # 2.3 Finalizar lote y actualizar inventario
    # -------------------------------------------------

    def test_finalizar_lote_actualiza_inventario(self):

        registrar_detalle_produccion(
            lote=self.lote,
            producto=self.producto,
            cantidad=35,
        )

        movimientos = finalizar_lote(
            lote=self.lote,
        )

        self.lote.refresh_from_db()

        stock = StockProducto.objects.get(
            producto=self.producto,
            ubicacion=self.bodega,
        )

        self.assertEqual(
            self.lote.estado,
            "FINALIZADO",
        )

        self.assertIsNotNone(
            self.lote.hora_fin,
        )

        self.assertEqual(
            stock.cantidad,
            35,
        )

        self.assertEqual(
            len(movimientos),
            1,
        )

        movimiento = MovimientoStockProducto.objects.get(
            lote_produccion=self.lote,
            producto=self.producto,
        )

        self.assertEqual(
            movimiento.tipo_movimiento,
            "ENTRADA",
        )

        self.assertEqual(
            movimiento.cantidad,
            35,
        )

        self.assertEqual(
            movimiento.ubicacion,
            self.bodega,
        )

    # -------------------------------------------------
    # 2.4 No finalizar lotes sin productos envasados
    # -------------------------------------------------

    def test_no_permite_finalizar_sin_productos(self):

        with self.assertRaises(ValidationError):

            finalizar_lote(
                lote=self.lote,
            )

        self.lote.refresh_from_db()

        self.assertEqual(
            self.lote.estado,
            "EN_PROCESO",
        )

        self.assertEqual(
            MovimientoStockProducto.objects.count(),
            0,
        )

    # -------------------------------------------------
    # 2.5 Evitar entradas duplicadas
    # -------------------------------------------------

    def test_no_permite_finalizar_dos_veces(self):

        registrar_detalle_produccion(
            lote=self.lote,
            producto=self.producto,
            cantidad=35,
        )

        finalizar_lote(
            lote=self.lote,
        )

        with self.assertRaises(ValidationError):

            finalizar_lote(
                lote=self.lote,
            )

        stock = StockProducto.objects.get(
            producto=self.producto,
            ubicacion=self.bodega,
        )

        self.assertEqual(
            stock.cantidad,
            35,
        )

        self.assertEqual(
            MovimientoStockProducto.objects.filter(
                lote_produccion=self.lote,
            ).count(),
            1,
        )
