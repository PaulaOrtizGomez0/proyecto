# cuentas/test_roles_unificados.py
from django.test import TestCase
from django.urls import reverse

from cuentas.models import Usuario


class RolesUnificadosTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            username="admin_roles_test",
            password="ClaveSegura2026!",
            rol=Usuario.Rol.ADMIN,
        )
        cls.gerente = Usuario.objects.create_user(
            username="gerente_roles_test",
            password="ClaveSegura2026!",
            rol=Usuario.Rol.GERENTE,
        )
        cls.operario = Usuario.objects.create_user(
            username="operario_roles_test",
            password="ClaveSegura2026!",
            rol=Usuario.Rol.OPERARIO,
        )
        cls.conductor = Usuario.objects.create_user(
            username="conductor_roles_test",
            password="ClaveSegura2026!",
            rol=Usuario.Rol.CONDUCTOR,
        )

    def test_solo_existen_los_cuatro_roles_definitivos(self):
        valores = {valor for valor, etiqueta in Usuario.Rol.choices}
        self.assertEqual(
            valores,
            {"ADMIN", "GERENTE", "OPERARIO", "CONDUCTOR"},
        )

    def test_login_redirige_a_panel_segun_rol(self):
        casos = [
            (self.admin, "panel_admin"),
            (self.gerente, "panel_gerente"),
            (self.operario, "panel_operario"),
            (self.conductor, "panel_conductor"),
        ]

        for usuario, nombre_url in casos:
            with self.subTest(rol=usuario.rol):
                self.client.logout()
                respuesta = self.client.post(
                    reverse("login"),
                    {
                        "username": usuario.username,
                        "password": "ClaveSegura2026!",
                    },
                )
                self.assertRedirects(
                    respuesta,
                    reverse(nombre_url),
                    fetch_redirect_response=False,
                )

    def test_conductor_no_accede_a_monitoreo_de_planta(self):
        self.client.force_login(self.conductor)
        respuesta = self.client.get(reverse("estado_estanques"))
        self.assertEqual(respuesta.status_code, 403)

    def test_gerente_puede_consultar_monitoreo_de_planta(self):
        self.client.force_login(self.gerente)
        respuesta = self.client.get(reverse("estado_estanques"))
        self.assertEqual(respuesta.status_code, 200)

    def test_operario_no_puede_administrar_usuarios(self):
        self.client.force_login(self.operario)
        respuesta = self.client.get(reverse("usuarios_list"))
        self.assertEqual(respuesta.status_code, 403)

    def test_conductor_puede_consultar_rutas(self):
        self.client.force_login(self.conductor)
        respuesta = self.client.get(reverse("logistica_rutas"))
        self.assertEqual(respuesta.status_code, 200)
