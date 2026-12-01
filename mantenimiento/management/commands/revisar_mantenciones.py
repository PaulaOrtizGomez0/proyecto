from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from mantenimiento.alertas import generar_alertas_mantenimiento


class Command(BaseCommand):

    help = "Revisa los vencimientos de mantenimiento preventivo."

    def add_arguments(self, parser):
        parser.add_argument(
            "--base-esperada",
            required=True
        )

    def handle(self, *args, **options):

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT current_database(), current_user"
            )
            base, usuario = cursor.fetchone()

        self.stdout.write(f"BASE ACTIVA: {base}")
        self.stdout.write(f"USUARIO: {usuario}")

        if base != options["base_esperada"]:
            raise CommandError("Base de datos incorrecta.")

        if usuario != "psm_user":
            raise CommandError("Usuario de conexion incorrecto.")

        resultado = generar_alertas_mantenimiento()

        self.stdout.write(f"Fecha: {resultado['fecha']}")
        self.stdout.write(
            f"Componentes revisados: {resultado['componentes']}"
        )
        self.stdout.write(
            f"Destinatarios: {resultado['destinatarios']}"
        )
        self.stdout.write(
            f"Alertas nuevas: {resultado['alertas_creadas']}"
        )
        self.stdout.write(
            f"Alertas existentes: {resultado['alertas_existentes']}"
        )

        self.stdout.write(
            self.style.SUCCESS("REVISION COMPLETADA")
        )
