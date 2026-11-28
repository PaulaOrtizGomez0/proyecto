
from django.contrib import admin

from .models import OrdenCompra, DetalleOrdenCompra


class DetalleOrdenCompraInline(admin.TabularInline):

    model = DetalleOrdenCompra

    extra = 0

    readonly_fields = (
        "subtotal",
    )

    fields = (
        "insumo",
        "cantidad",
        "costo_unitario",
        "subtotal",
    )

    def subtotal(self, obj):

        return obj.subtotal if obj.pk else "-"

    subtotal.short_description = "Subtotal"


@admin.register(OrdenCompra)
class OrdenCompraAdmin(admin.ModelAdmin):

    list_display = (
        "numero",
        "proveedor",
        "ubicacion",
        "fecha",
        "estado",
        "total",
    )

    list_filter = (
        "estado",
        "fecha",
        "ubicacion",
    )

    search_fields = (
        "numero",
        "proveedor__nombre",
    )

    readonly_fields = (
        "fecha_recepcion",
        "total",
    )

    inlines = [
        DetalleOrdenCompraInline,
    ]


@admin.register(DetalleOrdenCompra)
class DetalleOrdenCompraAdmin(admin.ModelAdmin):

    list_display = (
        "orden_compra",
        "insumo",
        "cantidad",
        "costo_unitario",
    )

    search_fields = (
        "orden_compra__numero",
        "insumo__nombre",
    )
