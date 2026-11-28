
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

from clientes.models import Cliente, SectorEntrega
from clientes.forms import ClienteForm


class ClienteRutTest(TestCase):

    def test_dv_se_calcula_automaticamente(self):
        sector = SectorEntrega.objects.create(nombre="Centro")

        cliente = Cliente.objects.create(
            rut="12345678",
            nombre="Prueba",
            direccion="Calle 1",
            sector_entrega=sector,
        )

        cliente.refresh_from_db()

        self.assertEqual(cliente.rut, "12345678")
        self.assertEqual(cliente.dv, "5")


class ClienteModuloTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.sector = SectorEntrega.objects.create(
            nombre="Centro"
        )

        cls.cliente_activo = Cliente.objects.create(
            rut="12345678",
            nombre="Cliente Activo QA",
            direccion="Calle 1",
            email="activo@example.com",
            telefono="+56900000001",
            sector_entrega=cls.sector,
            activo=True,
        )

        cls.cliente_inactivo = Cliente.objects.create(
            rut="11111111",
            nombre="Cliente Inactivo QA",
            direccion="Calle 2",
            sector_entrega=cls.sector,
            activo=False,
        )

        Usuario = get_user_model()
        cls.usuarios = {}

        for rol in ["ADMIN", "OPERARIO", "GERENTE", "CONDUCTOR"]:
            cls.usuarios[rol] = Usuario.objects.create_user(
                username=f"qa_{rol.lower()}",
                password="ClavePruebaQA2026!",
                rol=rol,
            )

    def datos_cliente(self):
        return {
            "rut_numero": "22222222",
            "nombre": "Cliente Nuevo QA",
            "direccion": "Calle Prueba 3",
            "email": "nuevo@example.com",
            "telefono": "+56900000003",
            "sector_entrega": self.sector.pk,
            "activo": True,
        }

    # ======================================
    # LISTADO Y PERMISOS
    # ======================================

    def test_admin_puede_listar_clientes(self):
        self.client.force_login(self.usuarios["ADMIN"])
        response = self.client.get(reverse("clientes_lista"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "clientes/cliente_list.html"
        )
        self.assertContains(response, "Cliente Activo QA")

    def test_operario_puede_listar_clientes(self):
        self.client.force_login(self.usuarios["OPERARIO"])
        response = self.client.get(reverse("clientes_lista"))
        self.assertEqual(response.status_code, 200)

    def test_gerente_puede_listar_clientes(self):
        self.client.force_login(self.usuarios["GERENTE"])
        response = self.client.get(reverse("clientes_lista"))
        self.assertEqual(response.status_code, 200)

    def test_conductor_no_puede_listar_clientes(self):
        self.client.force_login(self.usuarios["CONDUCTOR"])
        response = self.client.get(reverse("clientes_lista"))
        self.assertEqual(response.status_code, 403)

    def test_anonimo_no_puede_listar_clientes(self):
        response = self.client.get(reverse("clientes_lista"))
        self.assertEqual(response.status_code, 302)

    # ======================================
    # BUSQUEDA Y FILTROS
    # ======================================

    def test_busqueda_por_nombre(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"q": "Cliente Activo QA"},
        )

        self.assertContains(response, "Cliente Activo QA")
        self.assertNotContains(response, "Cliente Inactivo QA")

    def test_busqueda_por_rut(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"q": "12345678"},
        )

        self.assertContains(response, "Cliente Activo QA")
        self.assertNotContains(response, "Cliente Inactivo QA")

    def test_busqueda_por_rut_completo(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"q": "12.345.678-5"},
        )

        self.assertContains(response, "Cliente Activo QA")
        self.assertNotContains(response, "Cliente Inactivo QA")

    def test_busqueda_por_email(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"q": "activo@example.com"},
        )

        self.assertContains(response, "Cliente Activo QA")
        self.assertNotContains(response, "Cliente Inactivo QA")

    def test_filtro_clientes_activos(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"estado": "activo"},
        )

        self.assertContains(response, "Cliente Activo QA")
        self.assertNotContains(response, "Cliente Inactivo QA")

    def test_filtro_clientes_inactivos(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.get(
            reverse("clientes_lista"),
            {"estado": "inactivo"},
        )

        self.assertContains(response, "Cliente Inactivo QA")
        self.assertNotContains(response, "Cliente Activo QA")

    # ======================================
    # CREACION DE CLIENTES
    # ======================================

    def test_admin_puede_abrir_formulario(self):
        self.client.force_login(self.usuarios["ADMIN"])
        response = self.client.get(reverse("cliente_nuevo"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "clientes/cliente_form.html"
        )

    def test_operario_puede_abrir_formulario(self):
        self.client.force_login(self.usuarios["OPERARIO"])
        response = self.client.get(reverse("cliente_nuevo"))
        self.assertEqual(response.status_code, 200)

    def test_admin_puede_crear_cliente(self):
        self.client.force_login(self.usuarios["ADMIN"])

        response = self.client.post(
            reverse("cliente_nuevo"),
            self.datos_cliente(),
        )

        self.assertRedirects(
            response, reverse("clientes_lista")
        )

        cliente = Cliente.objects.get(rut="22222222")
        self.assertEqual(cliente.nombre, "Cliente Nuevo QA")
        self.assertEqual(
            cliente.dv,
            Cliente.calcular_dv(cliente.rut),
        )
        self.assertEqual(cliente.sector_entrega, self.sector)

    def test_operario_puede_crear_cliente(self):
        self.client.force_login(self.usuarios["OPERARIO"])

        response = self.client.post(
            reverse("cliente_nuevo"),
            self.datos_cliente(),
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Cliente.objects.filter(rut="22222222").exists()
        )

    def test_gerente_no_puede_abrir_formulario(self):
        self.client.force_login(self.usuarios["GERENTE"])
        response = self.client.get(reverse("cliente_nuevo"))
        self.assertEqual(response.status_code, 403)

    def test_conductor_no_puede_abrir_formulario(self):
        self.client.force_login(self.usuarios["CONDUCTOR"])
        response = self.client.get(reverse("cliente_nuevo"))
        self.assertEqual(response.status_code, 403)

    def test_gerente_no_puede_crear_mediante_post(self):
        self.client.force_login(self.usuarios["GERENTE"])

        total_anterior = Cliente.objects.count()

        response = self.client.post(
            reverse("cliente_nuevo"),
            self.datos_cliente(),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            Cliente.objects.count(), total_anterior
        )

    def test_conductor_no_puede_crear_mediante_post(self):
        self.client.force_login(self.usuarios["CONDUCTOR"])

        total_anterior = Cliente.objects.count()

        response = self.client.post(
            reverse("cliente_nuevo"),
            self.datos_cliente(),
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            Cliente.objects.count(), total_anterior
        )

    def test_anonimo_no_puede_crear_cliente(self):
        total_anterior = Cliente.objects.count()

        response = self.client.post(
            reverse("cliente_nuevo"),
            self.datos_cliente(),
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Cliente.objects.count(), total_anterior
        )

    # ======================================
    # VALIDACIONES DEL FORMULARIO
    # ======================================

    def test_rechaza_rut_duplicado(self):
        datos = self.datos_cliente()
        datos["rut_numero"] = "12345678"

        form = ClienteForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("rut_numero", form.errors)

    def test_rechaza_rut_con_letras(self):
        datos = self.datos_cliente()
        datos["rut_numero"] = "1234567A"

        form = ClienteForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("rut_numero", form.errors)

    def test_rechaza_rut_demasiado_corto(self):
        datos = self.datos_cliente()
        datos["rut_numero"] = "12345"

        form = ClienteForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("rut_numero", form.errors)

    def test_sector_entrega_obligatorio(self):
        datos = self.datos_cliente()
        datos.pop("sector_entrega")

        form = ClienteForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("sector_entrega", form.errors)

    def test_formulario_valido_guarda_rut_y_dv(self):
        form = ClienteForm(data=self.datos_cliente())

        self.assertTrue(form.is_valid(), form.errors)

        cliente = form.save()
        cliente.refresh_from_db()

        self.assertEqual(cliente.rut, "22222222")
        self.assertEqual(
            cliente.dv,
            Cliente.calcular_dv("22222222"),
        )

    # ======================================
    # REGISTRO PUBLICO
    # ======================================

    def test_pagina_publica_disponible(self):
        response = self.client.get(
            reverse("registro_cliente")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "clientes/registro_cliente.html"
        )

    def test_registro_publico_rechaza_post(self):
        total_anterior = Cliente.objects.count()

        response = self.client.post(
            reverse("registro_cliente"),
            self.datos_cliente(),
        )

        self.assertEqual(response.status_code, 405)
        self.assertEqual(
            Cliente.objects.count(), total_anterior
        )
