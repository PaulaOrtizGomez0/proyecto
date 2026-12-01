from django import template
from urllib.parse import urlencode

register = template.Library()

@register.simple_tag
def consulta_envase_whatsapp(producto):
    from ventas.views import WHATSAPP_NUMBER
    litros = int(producto.presentacion_litros)
    if litros not in (10, 20):
        return ""
    mensaje = (f"Hola, quisiera consultar disponibilidad y precio de un bidón "
               f"de {litros} litros con envase nuevo. Gracias.")
    return f"https://wa.me/{WHATSAPP_NUMBER}?{urlencode({'text': mensaje})}"
