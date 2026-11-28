
# produccion/urls.py

from django.urls import path

from .views import (
    PlanProduccionDiariaView,
    OrdenesProduccionListView,
    OrdenProduccionDetalleView,
    ConsumoInsumosView,
    LoteProduccionCreateView,
    IniciarLoteView,
    RegistrarDetalleProduccionView,
    FinalizarLoteView,
)


urlpatterns = [

    path(
        "plan-diario/",
        PlanProduccionDiariaView.as_view(),
        name="plan_produccion_diaria",
    ),

    path(
        "ordenes/",
        OrdenesProduccionListView.as_view(),
        name="ordenes_produccion_list",
    ),

    path(
        "lotes/nuevo/",
        LoteProduccionCreateView.as_view(),
        name="lote_produccion_nuevo",
    ),

    path(
        "orden/<int:pk>/",
        OrdenProduccionDetalleView.as_view(),
        name="orden_produccion_detalle",
    ),

    path(
        "orden/<int:pk>/iniciar/",
        IniciarLoteView.as_view(),
        name="lote_produccion_iniciar",
    ),

    path(
        "orden/<int:pk>/productos/registrar/",
        RegistrarDetalleProduccionView.as_view(),
        name="lote_producto_registrar",
    ),

    path(
        "orden/<int:pk>/finalizar/",
        FinalizarLoteView.as_view(),
        name="lote_produccion_finalizar",
    ),

    path(
        "consumo-insumos/",
        ConsumoInsumosView.as_view(),
        name="consumo_insumos",
    ),

]
