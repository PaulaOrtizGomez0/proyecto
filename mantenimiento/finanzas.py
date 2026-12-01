from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction

from auditoria.models import LogEvento
from finanzas.models import GastoOperacional

from .models import Mantenimiento


@transaction.atomic
def vincular_gasto_mantenimiento(
    mantenimiento_id,
    gasto_id,
    usuario
):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede vincular gastos."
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
            "No se pueden vincular gastos a mantenciones anuladas."
        )

    if mantencion.gasto_financiero_id is not None:

        raise ValidationError(
            "La mantencion ya tiene un gasto asociado."
        )

    if not mantencion.costo_total or mantencion.costo_total <= 0:

        raise ValidationError(
            "La mantencion debe tener un costo mayor que cero."
        )

    try:

        gasto = (
            GastoOperacional.objects
            .select_for_update()
            .get(pk=gasto_id, activo=True)
        )

    except GastoOperacional.DoesNotExist:

        raise ValidationError(
            "El gasto no existe o no esta disponible."
        )

    if gasto.estado not in ("PENDIENTE", "PAGADO"):

        raise ValidationError(
            "El gasto no tiene un estado financiero valido."
        )

    if gasto.origen != mantencion.origen:

        raise ValidationError(
            "No se pueden mezclar gastos reales y simulados."
        )

    if gasto.categoria.nombre.strip().casefold() != "mantenimiento":

        raise ValidationError(
            "El gasto debe pertenecer a la categoria Mantenimiento."
        )

    if not gasto.categoria.activo:

        raise ValidationError(
            "La categoria del gasto no esta activa."
        )

    if gasto.monto != mantencion.costo_total:

        raise ValidationError(
            "El monto del gasto debe coincidir con el costo de la mantencion."
        )

    if (
        gasto.fecha_devengo.year,
        gasto.fecha_devengo.month
    ) != (
        mantencion.fecha.year,
        mantencion.fecha.month
    ):

        raise ValidationError(
            "El gasto y la mantencion deben corresponder al mismo mes."
        )

    if Mantenimiento.objects.filter(
        gasto_financiero_id=gasto.pk
    ).exists():

        raise ValidationError(
            "Este gasto ya esta asociado a otra mantencion."
        )

    mantencion.gasto_financiero = gasto

    mantencion.save(
        update_fields=[
            "gasto_financiero",
            "updated_at"
        ]
    )

    LogEvento.objects.create(
        modulo="MANTENIMIENTO",
        severidad="INFO",
        descripcion=(
            f"Mantencion #{mantencion.pk} vinculada "
            f"al gasto financiero #{gasto.pk}. "
            f"Monto: {gasto.monto} CLP. "
            f"Origen: {gasto.origen}. "
            f"Usuario: {usuario.username} (ID {usuario.pk})."
        )
    )

    return mantencion


from finanzas.models import CategoriaGasto


@transaction.atomic
def crear_gasto_mantenimiento(
    mantenimiento_id,
    motivo,
    confirmar,
    usuario
):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede generar gastos."
        )

    if confirmar is not True:
        raise ValidationError(
            "Debes confirmar que corresponde a un gasto nuevo."
        )

    motivo = (motivo or "").strip()

    if not motivo or len(motivo) > 1000:
        raise ValidationError(
            "Debes indicar un motivo valido de hasta 1000 caracteres."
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
            "No se pueden generar gastos de mantenciones anuladas."
        )

    if mantencion.tipo == "ANTECEDENTE":
        raise ValidationError(
            "Los antecedentes historicos no generan gastos."
        )

    if mantencion.gasto_financiero_id is not None:
        raise ValidationError(
            "Esta mantencion ya tiene un gasto asociado."
        )

    if not mantencion.costo_total or mantencion.costo_total <= 0:
        raise ValidationError(
            "La mantencion debe tener un costo mayor que cero."
        )

    categorias = list(
        CategoriaGasto.objects.filter(
            nombre__iexact="Mantenimiento",
            activo=True
        )[:2]
    )

    if len(categorias) != 1:
        raise ValidationError(
            "Debe existir una categoria activa de mantenimiento."
        )

    categoria = categorias[0]

    posibles_duplicados = (
        GastoOperacional.objects
        .filter(
            categoria=categoria,
            origen=mantencion.origen,
            activo=True,
            monto=mantencion.costo_total,
            fecha_devengo__year=mantencion.fecha.year,
            fecha_devengo__month=mantencion.fecha.month,
            mantenimiento__isnull=True
        )
        .exclude(estado="ANULADO")
    )

    if posibles_duplicados.exists():

        raise ValidationError(
            "Existe un gasto del mismo monto y periodo. "
            "Revisa si corresponde vincular el gasto existente."
        )

    gasto = GastoOperacional(
        categoria=categoria,
        concepto=f"Mantencion #{mantencion.pk}",
        descripcion=mantencion.observaciones,
        monto=mantencion.costo_total,
        fecha_devengo=mantencion.fecha,
        fecha_pago=None,
        estado=GastoOperacional.Estado.PENDIENTE,
        origen=mantencion.origen,
        registrado_por=usuario,
        observaciones=motivo,
        activo=True
    )

    gasto.full_clean()
    gasto.save()

    vincular_gasto_mantenimiento(
        mantencion.pk,
        gasto.pk,
        usuario
    )

    LogEvento.objects.create(
        modulo="FINANZAS",
        severidad="INFO",
        descripcion=(
            f"Gasto #{gasto.pk} generado desde "
            f"mantencion #{mantencion.pk}. "
            f"Monto: {gasto.monto} CLP. "
            f"Origen: {gasto.origen}. "
            f"Estado: PENDIENTE. "
            f"Usuario: {usuario.username} (ID {usuario.pk}). "
            f"Motivo: {motivo}"
        )
    )

    return gasto


@transaction.atomic
def desvincular_gasto_mantenimiento(
    mantenimiento_id,
    gasto_esperado_id,
    motivo,
    confirmar,
    usuario
):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede desvincular gastos."
        )

    if confirmar is not True:
        raise ValidationError(
            "Debes confirmar la desvinculacion financiera."
        )

    motivo = (motivo or "").strip()

    if not motivo or len(motivo) > 1000:
        raise ValidationError(
            "Debes indicar un motivo valido de hasta 1000 caracteres."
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
            "No se pueden modificar mantenciones anuladas."
        )

    if mantencion.gasto_financiero_id is None:

        raise ValidationError(
            "La mantencion no tiene un gasto asociado."
        )

    if mantencion.gasto_financiero_id != gasto_esperado_id:

        raise ValidationError(
            "La asociacion financiera cambio. "
            "Actualiza la pantalla antes de continuar."
        )

    gasto = (
        GastoOperacional.objects
        .select_for_update()
        .get(pk=mantencion.gasto_financiero_id)
    )

    mantencion.gasto_financiero = None

    mantencion.save(
        update_fields=[
            "gasto_financiero",
            "updated_at"
        ]
    )

    descripcion = (
        f"Mantencion #{mantencion.pk} desvinculada "
        f"del gasto #{gasto.pk}. "
        f"Monto original: {gasto.monto} CLP. "
        f"Estado financiero conservado: {gasto.estado}. "
        f"Origen: {gasto.origen}. "
        f"Usuario: {usuario.username} (ID {usuario.pk}). "
        f"Motivo: {motivo}. "
        "El gasto financiero no fue eliminado ni modificado."
    )

    LogEvento.objects.create(
        modulo="MANTENIMIENTO",
        severidad="WARNING",
        descripcion=descripcion
    )

    LogEvento.objects.create(
        modulo="FINANZAS",
        severidad="WARNING",
        descripcion=descripcion
    )

    return mantencion

