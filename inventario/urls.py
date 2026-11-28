from django.urls import path

from .views import (
    InsumoListView,
    MovimientoInventarioListView,
    MovimientoInventarioCreateView,
    ProductoStockDashboardView,
    MovimientoStockProductoListView,
    MovimientoStockProductoCreateView,
)

urlpatterns = [
    # Productos terminados: inventario centralizado.
    path(
        "productos/",
        ProductoStockDashboardView.as_view(),
        name="inventario_producto_dashboard",
    ),
    path(
        "productos/movimientos/",
        MovimientoStockProductoListView.as_view(),
        name="inventario_producto_movimientos",
    ),
    path(
        "productos/movimientos/nuevo/",
        MovimientoStockProductoCreateView.as_view(),
        name="inventario_producto_movimiento_nuevo",
    ),

    # Insumos: rutas existentes.
    path("insumos/", InsumoListView.as_view(), name="inventario_insumos"),
    path(
        "movimientos/",
        MovimientoInventarioListView.as_view(),
        name="inventario_movimientos",
    ),
    path(
        "movimientos/nuevo/",
        MovimientoInventarioCreateView.as_view(),
        name="inventario_movimiento_nuevo",
    ),
]
