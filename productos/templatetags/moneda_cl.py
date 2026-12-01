from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django import template

register = template.Library()
CATEGORIA_NUEVOS = 'Bidones con envase nuevo'

@register.filter
def clp(value):
    try:
        n = Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        if not n.is_finite():
            return '—'
        return '$' + format(int(n), ',').replace(',', '.')
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        return '—'

@register.filter
def envase_nuevo(producto):
    return getattr(getattr(producto, 'categoria', None), 'nombre', '') == CATEGORIA_NUEVOS

@register.filter
def orden_aqua(productos):
    return sorted(productos, key=lambda p: (envase_nuevo(p), p.presentacion_litros, p.pk))
