from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from auditoria.models import LogEvento

from .models import ComponenteFiltracion
from .alertas import generar_alertas_mantenimiento


@transaction.atomic
def actualizar_frecuencia(componente_id, meses, motivo, usuario):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede modificar frecuencias."
        )

    if type(meses) is not int or not 1 <= meses <= 120:
        raise ValidationError(
            "La frecuencia debe estar entre 1 y 120 meses."
        )

    motivo = (motivo or "").strip()

    if not motivo:
        raise ValidationError(
            "Debes indicar el motivo de la modificacion."
        )

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            [31012026]
        )

    try:

        componente = (
            ComponenteFiltracion.objects
            .select_for_update(of=("self",))
            .get(
                pk=componente_id,
                activo=True,
                etapa__activo=True
            )
        )

    except ComponenteFiltracion.DoesNotExist:

        raise ValidationError(
            "El componente no se encuentra disponible."
        )

    anterior = componente.frecuencia_meses

    if anterior == meses:
        return componente

    componente.frecuencia_meses = meses

    componente.full_clean()

    componente.save(
        update_fields=[
            "frecuencia_meses",
            "updated_at"
        ]
    )

    LogEvento.objects.create(
        modulo="MANTENIMIENTO",
        severidad="INFO",
        descripcion=(
            f"Frecuencia preventiva modificada. "
            f"Componente: {componente.codigo}. "
            f"Frecuencia anterior: {anterior} meses. "
            f"Nueva frecuencia: {meses} meses. "
            f"Usuario: {usuario.username} (ID {usuario.pk}). "
            f"Motivo: {motivo}"
        )
    )

    generar_alertas_mantenimiento()

    return componente

