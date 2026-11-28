
# logistica/admin.py

from django.contrib import admin

from .models import Vehiculo, RutaEntrega, RutaPedido


# ==========================================
# VEHICULOS
# ==========================================

@admin.register(Vehiculo)
class VehiculoAdmin(admin.ModelAdmin):

    list_display = (
        "patente",
        "marca_modelo",
        "capacidad_carga_kg",
    )

    search_fields = (
        "patente",
        "marca_modelo",
    )

    ordering = ("patente",)


# ==========================================
# RUTAS DE ENTREGA
# ==========================================

class RutaPedidoInline(admin.TabularInline):

    model = RutaPedido
    extra = 0


@admin.register(RutaEntrega)
class RutaEntregaAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "fecha",
        "vehiculo",
        "conductor",
        "estado",
    )

    list_filter = (
        "estado",
        "fecha",
    )

    search_fields = (
        "vehiculo__patente",
        "conductor__username",
    )

    inlines = [
        RutaPedidoInline,
    ]


# ==========================================
# RELACION PEDIDOS Y RUTAS
# ==========================================

@admin.register(RutaPedido)
class RutaPedidoAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "ruta",
        "pedido",
        "fecha_hora_estado",
    )

    search_fields = (
        "pedido__numero",
        "ruta__vehiculo__patente",
    )
