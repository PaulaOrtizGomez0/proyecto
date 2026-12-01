"""Comprobaciones de integración invocadas dentro del clúster de pruebas."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@contextmanager
def process(args, env, log):
    with log.open("ab", buffering=0) as output:
        proc = subprocess.Popen(args, env=env, stdout=output, stderr=output)
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=15)


def wait_for(check):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.15)
    raise RuntimeError("Tiempo agotado en la verificación aislada.")


def run(private, pg_bin):
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connection
    from planta.models import Estanque
    import paho.mqtt.publish as publish

    with connection.cursor() as cursor:
        cursor.execute("SHOW data_directory")
        if Path(cursor.fetchone()[0]).resolve() != (private / "pgdata").resolve():
            raise RuntimeError("Se requiere la instancia QA.")
    call_command("migrate", interactive=False, verbosity=0)
    tank, _ = Estanque.objects.update_or_create(nombre="tanque 1", defaults={"capacidad_litros": 100})
    Estanque.objects.get_or_create(nombre="TANQUE 2", defaults={"tipo": "PURIFICADA"})

    env = os.environ.copy()
    env.update(MQTT_HOST="127.0.0.1", MQTT_PORT=str(port()), MQTT_TOPIC="qa/lecturas",
               MQTT_USERNAME="", MQTT_PASSWORD="", MQTT_CA_FILE="", PYTHONUNBUFFERED="1")
    mqtt_port = int(env["MQTT_PORT"])
    broker = Path(os.environ["ProgramFiles"]) / "mosquitto/mosquitto.exe"
    config = private / "broker.conf"
    config.write_text(f"listener {mqtt_port} 127.0.0.1\nallow_anonymous true\npersistence false\n",
                      encoding="ascii")
    listener_log = private / "receptor.log"

    def broker_ready():
        try:
            with socket.create_connection(("127.0.0.1", mqtt_port), timeout=0.3):
                return True
        except OSError:
            return False

    with process([str(broker), "-c", str(config)], env, private / "broker.log"):
        wait_for(broker_ready)
        publish.single(env["MQTT_TOPIC"], '{"nivel_pct":99,"contador_ir":1000}', retain=True,
                       hostname="127.0.0.1", port=mqtt_port)
        with process([sys.executable, "-B", "manage.py", "mqtt_listener"], env, listener_log):
            wait_for(lambda: b"Suscrito a qa/lecturas" in listener_log.read_bytes())
            wait_for(lambda: b"Mensaje retenido omitido" in listener_log.read_bytes())
            tank.refresh_from_db()
            if tank.nivel_agua == 99:
                raise RuntimeError("Se aplicó telemetría retenida.")
            def reading_saved():
                publish.single(env["MQTT_TOPIC"], '{"nivel_pct":45}', qos=1,
                               hostname="127.0.0.1", port=mqtt_port)
                tank.refresh_from_db()
                return tank.nivel_agua == 45
            wait_for(reading_saved)
    print("MQTT aislado: lectura del 45 % persistida en un estanque de 100 litros.")

    http_port = port()
    waitress = Path(sys.executable).with_name("waitress-serve.exe")
    with process([str(waitress), "--listen=127.0.0.1:" + str(http_port),
                  "App_psm.wsgi:application"], env, private / "web.log"):
        def login_ready():
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{http_port}/cuentas/login/",
                                            timeout=2) as r:
                    return r.status == 200 and b"csrfmiddlewaretoken" in r.read()
            except OSError:
                return False
        wait_for(login_ready)
    print("Waitress: formulario de ingreso con CSRF servido por HTTP en loopback.")

    cfg = settings.DATABASES["default"]
    env["PGPASSWORD"] = cfg["PASSWORD"]
    conn = ["-w", "-h", "127.0.0.1", "-p", str(cfg["PORT"]), "-U", cfg["USER"]]
    from db_operacion import run as respaldar
    from zipfile import ZipFile
    settings.MEDIA_ROOT.mkdir(exist_ok=True)
    muestra = settings.MEDIA_ROOT / "muestra_qa.txt"
    muestra.write_bytes(b"Planta San Miguel QA")
    carpeta = private / "respaldos"
    respaldar("respaldo", carpeta_respaldos=carpeta)
    dump, = carpeta.glob("*/*.dump")
    with ZipFile(dump.with_name("media.zip")) as archivos:
        if archivos.read(muestra.name) != muestra.read_bytes():
            raise RuntimeError("El respaldo multimedia no coincide.")
    archive = private / "qa.dump"
    os.link(dump, archive)
    with (private / "restauracion.log").open("wb") as log:
        def pg(tool, *args):
            subprocess.run([str(pg_bin / (tool + ".exe")), *conn, *args], env=env,
                           check=True, stdout=log, stderr=log)
        pg("createdb", "qa_recuperada")
        pg("pg_restore", "--exit-on-error", "--single-transaction", "-d", "qa_recuperada", str(archive))
    result = subprocess.check_output([str(pg_bin / "psql.exe"), *conn, "-XAt", "-d",
                                      "qa_recuperada", "-c",
                                      "SELECT nivel_agua FROM planta_estanque WHERE nombre='tanque 1'"],
                                     env=env, stderr=subprocess.DEVNULL)
    if float(result.strip()) != 45:
        raise RuntimeError("Falló la comprobación del respaldo restaurado.")
    print("Respaldo QA restaurado en otra base y lectura del estanque recuperada.")

