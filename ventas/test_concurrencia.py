from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

from django.core.exceptions import ValidationError
from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase

from clientes.models import Cliente, SectorEntrega
from inventario.models import Ubicacion, StockProducto, MovimientoStockProducto
from productos.models import Producto
from ventas.models import Pedido, DetallePedido
from ventas.services import CartLine, crear_pedido_desde_carrito


class CheckoutConcurrenciaTests(TransactionTestCase):
    def test_dos_compras_concurrentes_no_sobrevenden(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Esta prueba requiere PostgreSQL real.')

        sector = SectorEntrega.objects.create(nombre='Centro prueba')
        producto = Producto.objects.create(
            nombre='Bidon 20 L prueba', presentacion_litros=20,
            precio_lista=Decimal('2000.00'),
        )
        bodega = Ubicacion.objects.create(
            codigo='BOD-TEST', nombre='Bodega', tipo='BODEGA',
        )
        stock = StockProducto.objects.create(
            producto=producto, ubicacion=bodega, cantidad=15,
        )
        producto_id, sector_id = producto.pk, sector.pk
        barrera = Barrier(2, timeout=15)

        def comprar(indice):
            close_old_connections()
            try:
                p = Producto.objects.get(pk=producto_id)
                s = SectorEntrega.objects.get(pk=sector_id)
                datos = {
                    'nombre': f'Cliente prueba {indice}',
                    'correo': f'concurrencia{indice}@example.com',
                    'telefono': f'+5690000000{indice}',
                    'direccion': 'Calle ficticia 123',
                    'sector_entrega': s, 'rut_numero': '',
                    'forma_pago': 'EFECTIVO', 'comentarios': 'Prueba aislada',
                }
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '10s'")
                barrera.wait()
                try:
                    pedido = crear_pedido_desde_carrito(
                        [CartLine(p, 10, Decimal('2000.00'))], datos,
                        numero=f'WEB-CONC-{indice}',
                    )
                    return ('aceptado', pedido.pk)
                except ValidationError as error:
                    return ('rechazado', ' '.join(error.messages))
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futuros = [pool.submit(comprar, i) for i in (1, 2)]
            resultados = [f.result(timeout=35) for f in futuros]

        self.assertCountEqual([r[0] for r in resultados], ['aceptado', 'rechazado'])
        rechazo = next(r[1] for r in resultados if r[0] == 'rechazado')
        self.assertIn('Disponible: 5', rechazo)
        self.assertEqual(Pedido.objects.count(), 1)
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertEqual(DetallePedido.objects.get().cantidad, 10)
        self.assertEqual(Pedido.objects.get().estado, 'PENDIENTE')
        stock.refresh_from_db()
        self.assertEqual(stock.cantidad, 15)
        self.assertFalse(MovimientoStockProducto.objects.exists())
