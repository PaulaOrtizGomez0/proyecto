# ventas/urls.py
from django.urls import path
from . import views

app_name = "ventas"

urlpatterns = [
    path("pedidos/", views.PedidoListView.as_view(), name="ventas_pedidos"),
    path("pedidos/nuevo/", views.PedidoCreateView.as_view(), name="pedido_nuevo"),
    path("pedidos/<int:pk>/", views.PedidoDetalleView.as_view(), name="pedido_detalle"),
    path("pedidos/<int:pk>/cancelar/", views.PedidoCancelarView.as_view(), name="pedido_cancelar"),
    # carrito público
    path("carrito/", views.CarritoView.as_view(), name="carrito"),
    path("carrito/agregar/<int:producto_id>/", views.CarritoAgregarView.as_view(), name="carrito_agregar"),
    path("carrito/eliminar/<int:producto_id>/", views.CarritoEliminarView.as_view(), name="carrito_eliminar"),
    path("carrito/actualizar/<int:producto_id>/", views.carrito_actualizar, name="carrito_actualizar"),
    path(
    "checkout/confirmacion/",
    views.PedidoConfirmacionView.as_view(),
    name="pedido_confirmacion"
),
    # checkout público
    path("checkout/", views.CheckoutPublicoView.as_view(), name="checkout_publico"),
]
