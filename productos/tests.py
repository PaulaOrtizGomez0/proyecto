# productos/tests.py
from pathlib import Path
from tempfile import TemporaryDirectory
from django.test import TestCase
from django.urls import reverse
from .models import CategoriaProducto, Producto


class ProductoModelTest(TestCase):
    def test_str_producto(self):
        categoria = CategoriaProducto.objects.create(nombre="Bidones")
        producto = Producto.objects.create(
            nombre="Agua purificada",
            categoria=categoria,
            presentacion_litros=20,
            precio_lista=3000,
        )
        self.assertIn("20L", str(producto))

    def test_imagen_solo_para_producto_publicado(self):
        with TemporaryDirectory() as tmp, self.settings(MEDIA_ROOT=tmp):
            carpeta = Path(tmp) / "productos"
            carpeta.mkdir()
            (carpeta / "qa.png").write_bytes(b"QA")
            producto = Producto.objects.create(nombre="QA", presentacion_litros=20, precio_lista=1,
                                              image="productos/qa.png")
            url = producto.image.url
            with self.client.get(url) as respuesta:
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(b"".join(respuesta.streaming_content), b"QA")
            producto.activo = False
            producto.save(update_fields=["activo"])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.get(reverse("productos:detalle_publico", args=[producto.pk])).status_code, 404)
