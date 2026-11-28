"""Ejecuta las pruebas existentes con su propio PostgreSQL 18 en Windows."""
import os
import secrets
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from privacidad import restringir_carpeta

ROOT = Path(__file__).resolve().parents[1]
PG = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PostgreSQL/18/bin"


def run():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    private = ROOT / ("_privado_qa_" + datetime.now().strftime("%Y%m%d_%H%M%S")
                      + "_" + uuid4().hex[:8] + ".bak")
    private.mkdir()
    restringir_carpeta(private)
    data = private / "pgdata"
    password = secrets.token_urlsafe(40)
    pwfile = private / "bootstrap.pw"
    pwfile.write_text(password + "\n", encoding="ascii")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    with (private / "postgres.log").open("ab", buffering=0) as log:
        subprocess.run([str(PG / "initdb.exe"), "-D", str(data), "-A", "scram-sha-256",
                        "-U", "qa_local", "--pwfile", str(pwfile), "--encoding=UTF8",
                        "--locale=C"], check=True, stdout=log, stderr=log)

    def control(*args):
        subprocess.run([str(PG / "pg_ctl.exe"), "-D", str(data), *args],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    control("-l", str(private / "postgres.log"), "-o", "-h 127.0.0.1 -p " + port, "-w", "start")
    try:
        os.environ.update(DB_NAME="postgres", DB_HOST="127.0.0.1", DB_PORT=port, DB_USER="qa_local",
                          DB_PASSWORD=password, DJANGO_SECRET_KEY=secrets.token_urlsafe(55),
                          SENSORES_API_TOKEN=secrets.token_urlsafe(40), DJANGO_DEBUG="false",
                          DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1", DJANGO_SETTINGS_MODULE="App_psm.settings")
        import django
        django.setup()
        from django.conf import settings
        from django.core.management import call_command
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SHOW data_directory")
            if Path(cursor.fetchone()[0]).resolve() != data.resolve():
                raise RuntimeError("El directorio de datos no corresponde a QA.")
        settings.MEDIA_ROOT = private / "media"
        settings.STATIC_ROOT = private / "staticfiles"
        settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
        print("Instancia QA verificada.", flush=True)
        call_command("check")
        call_command("makemigrations", check=True, dry_run=True, interactive=False)
        call_command("collectstatic", interactive=False, verbosity=0)
        from piloto_aislado import run as verificar_piloto
        verificar_piloto(private, PG)
        call_command("test", interactive=False)
    finally:
        control("-m", "fast", "-w", "stop")


if __name__ == "__main__":
    run()

