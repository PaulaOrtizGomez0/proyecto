
from django.test import TestCase
from django.urls import reverse, resolve

from cuentas.models import Usuario
from cuentas.views import CustomLoginView


class PermisosRolesES2Test(TestCase):

    @classmethod
    def setUpTestData(cls):

        cls.admin_user = Usuario.objects.create_user(
            username="admin_es2",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.ADMIN
        )

        cls.operario = Usuario.objects.create_user(
            username="operario_es2",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.OPERARIO
        )

        cls.gerente = Usuario.objects.create_user(
            username="gerente_es2",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.GERENTE
        )

    def test_anonimo_no_accede_a_usuarios(self):

        respuesta = self.client.get(
            reverse("usuarios_list")
        )

        self.assertEqual(respuesta.status_code, 302)

    def test_operario_no_administra_usuarios(self):

        self.client.force_login(self.operario)

        respuesta = self.client.get(
            reverse("usuarios_list")
        )

        self.assertEqual(respuesta.status_code, 403)

    def test_gerente_no_administra_usuarios(self):

        self.client.force_login(self.gerente)

        respuesta = self.client.get(
            reverse("usuarios_list")
        )

        self.assertContains(respuesta, "Usuarios del sistema")
        self.assertNotContains(respuesta, reverse("usuario_create"))
        for name, args in [("usuario_create", []), ("usuario_update", [self.gerente.pk]),
                           ("usuario_delete", [self.gerente.pk])]:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name, args=args)).status_code, 403)


    def test_operario_no_accede_panel_admin(self):

        self.client.force_login(self.operario)

        respuesta = self.client.get(
            reverse("panel_admin")
        )

        self.assertEqual(respuesta.status_code, 403)

    def test_gerente_no_accede_panel_operario(self):

        self.client.force_login(self.gerente)

        respuesta = self.client.get(
            reverse("panel_operario")
        )

        self.assertEqual(respuesta.status_code, 403)

    def test_login_personalizado_esta_activo(self):

        vista = resolve(reverse("login"))

        self.assertIs(
            vista.func.view_class,
            CustomLoginView
        )

from cuentas.forms import (
    PerfilUsuarioForm,
    RegistroUsuarioForm,
)


class SeguridadFormulariosES2Test(TestCase):

    def test_perfil_no_expone_privilegios(self):

        usuario = Usuario.objects.create_user(
            username="operario_perfil",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.OPERARIO
        )

        formulario = PerfilUsuarioForm(
            instance=usuario,
            data={
                "first_name": "Operario",
                "last_name": "Prueba",
                "email": "operario@example.com",
                "rut_numero": "",
                "rol": "ADMIN",
                "is_staff": "on",
                "is_superuser": "on",
            }
        )

        self.assertTrue(
            formulario.is_valid(),
            formulario.errors
        )

        formulario.save()

        usuario.refresh_from_db()

        self.assertEqual(
            usuario.rol,
            Usuario.Rol.OPERARIO
        )

        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    def test_registro_no_permita_privilegios(self):

        formulario = RegistroUsuarioForm(
            data={
                "username": "usuario_nuevo",
                "email": "nuevo@example.com",
                "rut_numero": "12345678",
                "rol": "ADMIN",
                "is_staff": "on",
                "password1": "PruebaSegura2026!",
                "password2": "PruebaSegura2026!",
            }
        )

        self.assertTrue(
            formulario.is_valid(),
            formulario.errors
        )

        usuario = formulario.save()

        self.assertEqual(
            usuario.rol,
            Usuario.Rol.OPERARIO
        )

        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertFalse(usuario.is_active)

from cuentas.forms import (
    PerfilUsuarioForm,
    RegistroUsuarioForm,
)


class SeguridadFormulariosES2Test(TestCase):

    def test_perfil_no_expone_privilegios(self):

        usuario = Usuario.objects.create_user(
            username="operario_perfil",
            password="PruebaSegura2026!",
            rol=Usuario.Rol.OPERARIO
        )

        formulario = PerfilUsuarioForm(
            instance=usuario,
            data={
                "first_name": "Operario",
                "last_name": "Prueba",
                "email": "operario@example.com",
                "rut_numero": "",
                "rol": "ADMIN",
                "is_staff": "on",
                "is_superuser": "on",
            }
        )

        self.assertTrue(
            formulario.is_valid(),
            formulario.errors
        )

        formulario.save()

        usuario.refresh_from_db()

        self.assertEqual(
            usuario.rol,
            Usuario.Rol.OPERARIO
        )

        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)

    def test_registro_no_permita_privilegios(self):

        formulario = RegistroUsuarioForm(
            data={
                "username": "usuario_nuevo",
                "email": "nuevo@example.com",
                "rut_numero": "12345678",
                "rol": "ADMIN",
                "is_staff": "on",
                "password1": "PruebaSegura2026!",
                "password2": "PruebaSegura2026!",
            }
        )

        self.assertTrue(
            formulario.is_valid(),
            formulario.errors
        )

        usuario = formulario.save()

        self.assertEqual(
            usuario.rol,
            Usuario.Rol.OPERARIO
        )

        self.assertFalse(usuario.is_staff)
        self.assertFalse(usuario.is_superuser)
        self.assertFalse(usuario.is_active)
