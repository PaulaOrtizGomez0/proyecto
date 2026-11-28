# core/mixins.py
from django.core.exceptions import PermissionDenied
from django.contrib.auth.mixins import UserPassesTestMixin


class RolRequiredMixin(UserPassesTestMixin):
    """
    Control de acceso compartido por las aplicaciones del sistema.

    Uso:
        rol_requerido = "ADMIN"

    o:
        roles_permitidos = ["ADMIN", "OPERARIO"]

    Si no se define una restricción de rol, se exige únicamente
    que el usuario esté autenticado.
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
