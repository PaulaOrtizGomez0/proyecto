# cuentas/mixins.py
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin


class RolRequiredMixin(UserPassesTestMixin):
    """
    Exige autenticación y valida el rol del usuario.

    Se puede configurar de dos formas:
      rol_requerido = "ADMIN"
      roles_permitidos = ["ADMIN", "GERENTE"]

    Si no se define ninguno, basta con estar autenticado.
    Los superusuarios conservan acceso administrativo.
    """

    rol_requerido = None
    roles_permitidos = None

    def test_func(self):
        user = self.request.user

        if not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        if self.roles_permitidos is not None:
            return user.rol in self.roles_permitidos

        if self.rol_requerido is not None:
            return user.rol == self.rol_requerido

        return True

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied(
                "No tienes permisos para acceder a esta sección."
            )
        return super().handle_no_permission()
