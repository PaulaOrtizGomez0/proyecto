from django.contrib import admin
from .models import Pedido, DetallePedido

class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    can_delete = False
    readonly_fields = ("activo", "producto", "cantidad", "precio_unitario", "subtotal")
    def has_add_permission(self, request, obj=None):
        return False
    def has_change_permission(self, request, obj=None):
        return False

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    list_display = ("numero", "cliente", "fecha", "estado", "origen", "forma_pago", "total")
    list_filter = ("estado", "origen", "forma_pago", "fecha")
    search_fields = ("numero", "cliente__nombre", "cliente__rut")
    inlines = [DetallePedidoInline]
    actions = None
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
