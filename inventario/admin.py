from django.contrib import admin

from .models import (
    Ubicacion,
    Insumo,
    StockInsumo,
    StockProducto,
    MovimientoInventario,
    MovimientoStockProducto,
)


@admin.register(Ubicacion)
class UbicacionAdmin(admin.ModelAdmin):
    list_display = ("codigo", "nombre", "tipo", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("codigo", "nombre")


@admin.register(Insumo)
class InsumoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo_insumo", "unidad", "stock_min", "activo")
    list_filter = ("tipo_insumo", "activo")
    search_fields = ("nombre",)


@admin.register(StockInsumo)
class StockInsumoAdmin(admin.ModelAdmin):
    list_display = ("insumo", "ubicacion", "cantidad")
    list_filter = ("ubicacion",)
    search_fields = ("insumo__nombre", "ubicacion__nombre")


@admin.register(StockProducto)
class StockProductoAdmin(admin.ModelAdmin):
    list_display = ("producto", "ubicacion", "cantidad", "updated_at")
    list_filter = ("ubicacion",)
    search_fields = ("producto__nombre", "ubicacion__nombre")


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "insumo",
        "ubicacion",
        "tipo_movimiento",
        "cantidad",
    )
    list_filter = ("tipo_movimiento", "ubicacion")
    search_fields = ("insumo__nombre", "comentario")
    readonly_fields = ("created_at", "updated_at")


@admin.register(MovimientoStockProducto)
class MovimientoStockProductoAdmin(admin.ModelAdmin):
    list_display = (
        "created_at",
        "producto",
        "tipo_movimiento",
        "cantidad",
        "ubicacion",
        "pedido",
        "usuario",
    )
    list_filter = ("tipo_movimiento", "ubicacion", "created_at")
    search_fields = (
        "producto__nombre",
        "pedido__numero",
        "usuario__username",
        "comentario",
    )
    readonly_fields = ("created_at", "updated_at")
