from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.utils import timezone

from auditoria.models import LogEvento

from .models import (
    ComponenteFiltracion,
    Mantenimiento,
    DetalleMantenimiento
)

from .alertas import generar_alertas_mantenimiento


@transaction.atomic
def registrar_mantenimiento(form, usuario):

    # Seguridad del lado del servidor.
    if not usuario.is_authenticated or not usuario.is_active:
        raise PermissionDenied("Usuario no autorizado.")

    if usuario.rol != "ADMIN" and not usuario.is_superuser:
        raise PermissionDenied(
            "Solo el administrador puede registrar mantenciones."
        )

    if not form.is_bound or not form.is_valid():
        raise ValidationError("Formulario de mantencion invalido.")

    datos = form.cleaned_data

    # Evitar conflictos con la revision automatica de alertas.
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s)",
            [31012026]
        )

    ids = list(
        datos["componentes"].values_list("pk", flat=True)
    )

    componentes = list(
        ComponenteFiltracion.objects
        .select_for_update(of=("self",))
        .filter(
            pk__in=ids,
            activo=True,
            etapa__activo=True
        )
        .order_by("pk")
    )

    if not componentes or len(componentes) != len(ids):
        raise ValidationError(
            "Uno o mas componentes no estan disponibles."
        )

    if datos["fecha"] > timezone.localdate():
        raise ValidationError(
            "La fecha de mantencion no puede ser futura."
        )

    for componente in componentes:
        if (
            componente.fecha_instalacion
            and datos["fecha"] < componente.fecha_instalacion
        ):
            raise ValidationError(
                f"La fecha es anterior a la instalacion de {componente.codigo}."
            )

    responsable = usuario

    if datos["tipo"] == Mantenimiento.Tipo.ANTECEDENTE:
        responsable = None

    mantenimiento = Mantenimiento.objects.create(
        fecha=datos["fecha"],
        tipo=datos["tipo"],
        origen=datos["origen"],
        responsable=responsable,
        registrado_por=usuario,
        costo_total=datos["costo_total"],
        observaciones=datos["observaciones"],
        activo=True
    )

    detalles = []

    for componente in componentes:

        detalles.append(
            DetalleMantenimiento(
                mantenimiento=mantenimiento,
                componente=componente,
                accion=datos["accion"],
                descripcion=datos["observaciones"],
                repuestos_utilizados=datos["repuestos_utilizados"],
                reinicia_ciclo=datos["reinicia_ciclo"],
                activo=True
            )
        )

    DetalleMantenimiento.objects.bulk_create(detalles)

    codigos = ", ".join(
        componente.codigo for componente in componentes
    )

    LogEvento.objects.create(
        modulo="MANTENIMIENTO",
        severidad="INFO",
        descripcion=(
            f"Mantencion #{mantenimiento.pk} registrada. "
            f"Usuario: {usuario.username} (ID {usuario.pk}). "
            f"Fecha: {mantenimiento.fecha}. "
            f"Tipo: {mantenimiento.tipo}. "
            f"Origen: {mantenimiento.origen}. "
            f"Componentes: {codigos}. "
            f"Reinicio preventivo: {datos['reinicia_ciclo']}. "
            f"Costo: {mantenimiento.costo_total} CLP."
        )
    )

    if mantenimiento.origen == Mantenimiento.Origen.REAL:
        generar_alertas_mantenimiento()

    return mantenimiento

