
from django.urls import path

from .views import (
    OrdenCompraListView,
    OrdenCompraCreateView,
    OrdenCompraDetailView,
    OrdenCompraReceiveView,
)


urlpatterns = [

    path(
        "ordenes/",
        OrdenCompraListView.as_view(),
        name="compras_ordenes",
    ),

    path(
        "ordenes/nueva/",
        OrdenCompraCreateView.as_view(),
        name="compras_orden_nueva",
    ),

    path(
        "ordenes/<int:pk>/",
        OrdenCompraDetailView.as_view(),
        name="compras_orden_detalle",
    ),

    path(
        "ordenes/<int:pk>/recepcionar/",
        OrdenCompraReceiveView.as_view(),
        name="compras_orden_recepcionar",
    ),

]
