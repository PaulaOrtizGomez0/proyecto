from pathlib import Path
from django.conf import settings
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from django.views.generic import ListView, DetailView

from .models import Producto


class CatalogoPublicoView(ListView):
    """
    Vista de catálogo público para clientes (no requiere login).
    """
    model = Producto
    template_name = "cliente_publico/catalogo.html"
    context_object_name = "productos"

    def get_queryset(self):
        # Solo productos activos, ordenados por nombre y presentación
        return Producto.objects.filter(activo=True).order_by("nombre", "presentacion_litros")


class ProductoDetallePublicoView(DetailView):
    """
    Detalle de producto público para clientes.
    """
    model = Producto
    template_name = "cliente_publico/detalle_producto.html"
    context_object_name = "producto"
    queryset = Producto.objects.filter(activo=True)


@require_safe
def imagen_producto(request, nombre):
    """Publica solo imágenes del catálogo. Las inactivas requieren permiso de administración."""
    imagen = "productos/" + nombre
    productos = Producto.objects.filter(image=imagen)
    if not (request.user.is_staff and request.user.has_perm("productos.view_producto")):
        productos = productos.filter(activo=True)
    if not productos.exists():
        raise Http404
    directorio = (Path(settings.MEDIA_ROOT) / "productos").resolve()
    archivo = (directorio / nombre).resolve()
    tipos = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
             ".webp": "image/webp", ".gif": "image/gif", ".avif": "image/avif"}
    tipo = tipos.get(archivo.suffix.lower())
    if not tipo or not archivo.is_relative_to(directorio) or not archivo.is_file():
        raise Http404
    respuesta = FileResponse(archivo.open("rb"), content_type=tipo)
    respuesta["Content-Security-Policy"] = "sandbox; default-src 'none'"
    respuesta["Cache-Control"] = "private, no-cache"
    return respuesta
