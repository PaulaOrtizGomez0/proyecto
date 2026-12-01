from django.urls import path

from .views import (
    MantenimientoDashboardView,
    MantenimientoCreateView,
    HistorialComponenteView,
    ConfigurarFrecuenciaView,
    AnularMantenimientoView,
    IntegracionFinancieraView,
    DesvincularGastoView
)

app_name = "mantenimiento"

urlpatterns = [
    path(
        "",
        MantenimientoDashboardView.as_view(),
        name="dashboard"
    ),
    path(
        "registrar/",
        MantenimientoCreateView.as_view(),
        name="registrar"
    ),
    path(
        "historial/<str:codigo>/",
        HistorialComponenteView.as_view(),
        name="historial"
    ),
    path(
        "configurar/<str:codigo>/",
        ConfigurarFrecuenciaView.as_view(),
        name="configurar"
    ),
    path(
        "anular/<int:pk>/",
        AnularMantenimientoView.as_view(),
        name="anular"
    ),
    path(
        "finanzas/<int:pk>/",
        IntegracionFinancieraView.as_view(),
        name="finanzas"
    ),
    path(
        "desvincular/<int:pk>/",
        DesvincularGastoView.as_view(),
        name="desvincular"
    ),
]
