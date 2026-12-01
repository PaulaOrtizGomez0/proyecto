"""Retirar los actuadores del ORM preservando la tabla y el vínculo histórico."""
from importlib import import_module

from django.db import migrations

original = import_module("sensores.migrations.0005_remove_reglacontrol_actuador_and_more")


class Migration(migrations.Migration):
    replaces = [("sensores", "0005_remove_reglacontrol_actuador_and_more")]
    dependencies = original.Migration.dependencies
    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL("ALTER TABLE sensores_reglacontrol ALTER COLUMN actuador_id DROP NOT NULL")
            ],
            state_operations=original.Migration.operations,
        )
    ]
