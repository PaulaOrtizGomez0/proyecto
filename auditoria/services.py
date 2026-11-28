
from django.http import HttpRequest

from .models import LogAcceso, LogEvento


def registrar_acceso(request: HttpRequest, accion: str) -> LogAcceso:
    """
    Registra el acceso y conserva la identidad histórica del usuario.
    La identificación permanece aunque posteriormente se elimine
    la cuenta asociada.
    """

    usuario = (
        request.user
        if request.user.is_authenticated
        else None
    )

    if usuario:
        identificador = (
            f"{usuario.get_username()} (ID: {usuario.pk})"
        )
    else:
        identificador = "ANONIMO"

    ip = request.META.get("REMOTE_ADDR")

    user_agent = request.META.get(
        "HTTP_USER_AGENT",
        ""
    )[:255]

    return LogAcceso.objects.create(
        usuario=usuario,
        usuario_identificador=identificador,
        ip=ip,
        user_agent=user_agent,
        accion=accion,
    )


def registrar_evento(
    modulo: str,
    descripcion: str,
    severidad: str = "INFO"
) -> LogEvento:
    """
    Registra un evento relevante de negocio o del sistema.
    """

    return LogEvento.objects.create(
        modulo=modulo,
        descripcion=descripcion,
        severidad=severidad,
    )
