from django.views.generic import RedirectView
from django.urls import path
from .views import ClienteListView, ClienteCreateView, RegistroClienteView

urlpatterns = [
    path("", ClienteListView.as_view(), name="clientes_lista"),
    path("nuevo/", ClienteCreateView.as_view(), name="cliente_nuevo"),
    path("registro/", RedirectView.as_view(url="/productos/catalogo/", permanent=False), name="registro_cliente"),
]
