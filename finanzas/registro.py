
from django.core.exceptions import (
    PermissionDenied,
    ValidationError
)

from django.db import connection, transaction
from django.utils import timezone

from auditoria.models import LogEvento

from .models import CategoriaGasto, GastoOperacional


@transaction.atomic
def registrar_gasto_manual(form, usuario):

    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede registrar gastos."
        )

    if not form.is_bound or not form.is_valid():
        raise ValidationError("Formulario financiero no valido.")

    datos = form.cleaned_data

    if not datos["confirmar"]:
        raise ValidationError(
            "Debes confirmar el registro del gasto."
        )

    if datos["fecha_devengo"] > timezone.localdate():
        raise ValidationError("Fecha futura no permitida.")

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            [31012026]
        )

    categoria = (
        CategoriaGasto.objects
        .select_for_update()
        .filter(
            pk=datos["categoria"].pk,
            activo=True
        )
        .first()
    )

    if categoria is None:
        raise ValidationError(
            "La categoria ya no se encuentra disponible."
        )

    posibles = GastoOperacional.objects.filter(
        activo=True,
        categoria=categoria,
        origen=datos["origen"],
        monto=datos["monto"],
        estado__in=["PENDIENTE", "PAGADO"]
    )

    if posibles.filter(
        fecha_devengo=datos["fecha_devengo"]
    ).exists():

        raise ValidationError(
            "Existe un gasto de la misma categoria, "
            "fecha y monto. Revisa el registro existente."
        )

    periodo = posibles.filter(
        fecha_devengo__year=datos["fecha_devengo"].year,
        fecha_devengo__month=datos["fecha_devengo"].month
    )

    if periodo.filter(
        recurrente__isnull=False
    ).exists():

        raise ValidationError(
            "Existe un gasto recurrente compatible "
            "durante este mes."
        )

    if (
        categoria.nombre.strip().casefold() == "mantenimiento"
        and periodo.exists()
    ):

        raise ValidationError(
            "Existe un gasto de mantenimiento del mismo "
            "monto durante este mes. Revisa su asociacion."
        )

    gasto = GastoOperacional(
        categoria=categoria,
        concepto=datos["concepto"].strip(),
        descripcion=datos["descripcion"],
        monto=datos["monto"],
        fecha_devengo=datos["fecha_devengo"],
        fecha_pago=None,
        estado="PENDIENTE",
        origen=datos["origen"],
        comprobante=datos["comprobante"],
        registrado_por=usuario,
        activo=True
    )

    gasto.full_clean()
    gasto.save()

    LogEvento.objects.create(
        modulo="FINANZAS",
        severidad="INFO",
        descripcion=(
            f"Gasto manual #{gasto.pk} registrado. "
            f"Categoria: {categoria.nombre}. "
            f"Monto: {gasto.monto} CLP. "
            f"Origen: {gasto.origen}. "
            f"Estado: PENDIENTE. "
            f"Usuario: {usuario.username} "
            f"(ID {usuario.pk})."
        )
    )

    return gasto

