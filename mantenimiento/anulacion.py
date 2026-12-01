from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from auditoria.models import LogEvento

from .models import Mantenimiento
from .alertas import generar_alertas_mantenimiento


@transaction.atomic
def anular_mantenimiento(mantenimiento_id, motivo, usuario):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede anular mantenciones."
        )

    motivo = (motivo or "").strip()

    if not motivo:
        raise ValidationError(
            "Debes indicar el motivo de la anulacion."
        )

    if len(motivo) > 1000:
        raise ValidationError(
            "El motivo no puede superar los 1000 caracteres."
        )

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            [31012026]
        )

    try:

        mantencion = (
            Mantenimiento.objects
            .select_for_update()
            .get(pk=mantenimiento_id)
        )

    except Mantenimiento.DoesNotExist:

        raise ValidationError(
            "La mantencion no existe."
        )

    if not mantencion.activo:
        raise ValidationError(
            "Esta mantencion ya se encuentra anulada."
        )

    if mantencion.gasto_financiero_id is not None:
        raise ValidationError(
            "La mantencion tiene un gasto financiero asociado. "
            "Debes revisar la relacion financiera antes de anularla."
        )

    codigos = ", ".join(
        mantencion.detalles.values_list(
            "componente__codigo",
            flat=True
        )
    )

    mantencion.activo = False
    mantencion.motivo_anulacion = motivo

    mantencion.save(
        update_fields=[
            "activo",
            "motivo_anulacion",
            "updated_at"
        ]
    )

    LogEvento.objects.create(
        modulo="MANTENIMIENTO",
        severidad="WARNING",
        descripcion=(
            f"Mantencion #{mantencion.pk} anulada. "
            f"Fecha original: {mantencion.fecha}. "
            f"Origen: {mantencion.origen}. "
            f"Componentes: {codigos}. "
            f"Usuario: {usuario.username} (ID {usuario.pk}). "
            f"Motivo: {motivo}"
        )
    )

    if mantencion.origen == Mantenimiento.Origen.REAL:
        generar_alertas_mantenimiento()

    return mantencion

