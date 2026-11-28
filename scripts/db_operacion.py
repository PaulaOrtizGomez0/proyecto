"""Operaciones PostgreSQL de lectura usando la configuración efectiva de Django."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
from datetime import datetime

from privacidad import restringir_carpeta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "App_psm.settings")


def run(action):
    import django
    django.setup()
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    with connection.cursor() as cursor:
        cursor.execute("SET default_transaction_read_only = on")
        cursor.execute("SELECT current_setting('server_version')")
        print("PostgreSQL", cursor.fetchone()[0])
    if action == "verificar":
        executor = MigrationExecutor(connection)
        executor.loader.check_consistent_history(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
        print("Migraciones pendientes", len(plan))
        return int(bool(plan))

    config = connection.settings_dict
    env = dict(os.environ, PGPASSWORD=str(config["PASSWORD"]), PGCONNECT_TIMEOUT="10")
    bindir = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PostgreSQL/18/bin"

    def tool(name):
        path = shutil.which(name) or str(bindir / (name + ".exe"))
        if not Path(path).is_file():
            raise FileNotFoundError(name)
        return path

    dump, restore = tool("pg_dump"), tool("pg_restore")
    folder = ROOT / "respaldos"
    folder.mkdir(exist_ok=True)
    name = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid4().hex[:8]
    folder = folder / name
    folder.mkdir()
    restringir_carpeta(folder)
    partial = folder / (name + ".partial")
    final = folder / (name + ".dump")
    with partial.open("xb") as output:
        subprocess.run([dump, "-w", "-Fc", "-h", str(config["HOST"]), "-p",
                        str(config["PORT"]), "-U", config["USER"], "-d", config["NAME"]],
                       stdout=output, stderr=subprocess.DEVNULL, env=env, check=True)
    subprocess.run([restore, "--file", os.devnull, str(partial)], check=True,
                   stderr=subprocess.DEVNULL)
    partial.rename(final)
    print("Respaldo legible", final.name)
    return 0


if __name__ == "__main__":
    if sys.argv[1:] not in (["verificar"], ["respaldo"]):
        raise SystemExit("Use verificar o respaldo.")
    try:
        result = run(sys.argv[1])
    except Exception as error:
        print("Operación interrumpida.", type(error).__name__,
              "Revise la configuración privada, el servicio y los permisos.")
        result = 1
    raise SystemExit(result)

