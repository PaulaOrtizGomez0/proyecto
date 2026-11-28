# core/decorators.py
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles_permitidos):
    """
    Restringe una vista basada en función a uno o más roles.

    Ejemplo:
        @rol_requerido("ADMIN", "GERENTE")
        def reporte(request):
            ...

    Los superusuarios tienen acceso administrativo.
    """

    roles = set(roles_permitidos)

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user = request.user

            if not user.is_superuser and roles and user.rol not in roles:
                raise PermissionDenied(
                    "No tienes permisos para realizar esta operación."
                )

            return view_func(request, *args, **kwargs)

        return _wrapped_view

    return decorator
