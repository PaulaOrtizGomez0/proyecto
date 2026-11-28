
# logistica/urls.py

from django.urls import path

from .views import (
    RutaEntregaListView,
    RutaEntregaCreateView,
    RutaEntregaDetailView,
    actualizar_estado_ruta,
)

urlpatterns = [

    path(
        "rutas/",
        RutaEntregaListView.as_view(),
        name="logistica_rutas"
    ),

    path(
        "rutas/nueva/",
        RutaEntregaCreateView.as_view(),
        name="logistica_ruta_nueva"
    ),

    path(
        "rutas/<int:pk>/",
        RutaEntregaDetailView.as_view(),
        name="logistica_ruta_detalle"
    ),

    path(
        "rutas/<int:pk>/estado/",
        actualizar_estado_ruta,
        name="logistica_actualizar_estado"
    ),

]
