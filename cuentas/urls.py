
# cuentas/urls.py

from django.urls import path

from .views import (
    CustomLoginView,
    CustomLogoutView,
    PanelAdminView,
    PanelOperarioView,
    PanelConductorView,
    PanelGerenteView,
    UsuarioListView,
    UsuarioCreateView,
    UsuarioUpdateView,
    UsuarioDeleteView,
    PerfilView,
)

urlpatterns = [

    # AUTENTICACION
    path(
        "login/",
        CustomLoginView.as_view(),
        name="login"
    ),

    path(
        "logout/",
        CustomLogoutView.as_view(),
        name="logout"
    ),

    # PERFIL
    path(
        "perfil/",
        PerfilView.as_view(),
        name="perfil"
    ),

    # PANELES POR ROL
    path(
        "panel/admin/",
        PanelAdminView.as_view(),
        name="panel_admin"
    ),

    path(
        "panel/operario/",
        PanelOperarioView.as_view(),
        name="panel_operario"
    ),

    path(
        "panel/conductor/",
        PanelConductorView.as_view(),
        name="panel_conductor"
    ),

    path(
        "panel/gerente/",
        PanelGerenteView.as_view(),
        name="panel_gerente"
    ),

    # ADMINISTRACION DE USUARIOS
    path(
        "usuarios/",
        UsuarioListView.as_view(),
        name="usuarios_list"
    ),

    path(
        "usuarios/nuevo/",
        UsuarioCreateView.as_view(),
        name="usuario_create"
    ),

    path(
        "usuarios/<int:pk>/editar/",
        UsuarioUpdateView.as_view(),
        name="usuario_update"
    ),

    path(
        "usuarios/<int:pk>/eliminar/",
        UsuarioDeleteView.as_view(),
        name="usuario_delete"
    ),
]
