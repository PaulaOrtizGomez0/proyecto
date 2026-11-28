from django.contrib import admin
from django.test import SimpleTestCase
from django.urls import Resolver404, resolve

from .models import RutaEntrega, RutaPedido, Vehiculo


class LogisticaRetiradaTests(SimpleTestCase):
    def test_rutas_retiradas(self):
        for path in ("/cuentas/panel/conductor/", "/logistica/rutas/", "/logistica/rutas/nueva/",
                     "/logistica/rutas/1/", "/logistica/rutas/1/estado/"):
            with self.subTest(path=path), self.assertRaises(Resolver404):
                resolve(path)

    def test_modelos_historicos_fuera_del_admin(self):
        for model in (RutaEntrega, RutaPedido, Vehiculo):
            with self.subTest(model=model):
                self.assertFalse(admin.site.is_registered(model))
