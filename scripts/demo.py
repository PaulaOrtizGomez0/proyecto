"""Demostración local con la base sintética recuperada por scripts/pruebas.py."""
import argparse
import ipaddress
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

from piloto_aislado import port, process

ROOT = Path(__file__).resolve().parents[1]
PG = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "PostgreSQL/18/bin"


def run(action, host="127.0.0.1", http_port=8000):
    if not 1 <= http_port <= 65535:
        raise SystemExit("Puerto HTTP inválido.")
    ip = ipaddress.IPv4Address(host)
    if not ip.is_loopback:
        if not ip.is_private or action == "detener":
            raise SystemExit("Seleccione una IPv4 privada del notebook.")
        check = """$ErrorActionPreference='Stop'
$a=Get-NetIPAddress -AddressFamily IPv4 -IPAddress $env:PSM_QA_IP
$p=Get-NetConnectionProfile -InterfaceIndex $a.InterfaceIndex
if($p.NetworkCategory -ne 'Private'){exit 1}
if(!(Get-NetAdapter -Physical | Where-Object ifIndex -eq $a.InterfaceIndex)){exit 1}
"""
        probe = subprocess.run(["powershell.exe", "-NoProfile", "-Command", check],
                               env=dict(os.environ, PSM_QA_IP=host), capture_output=True)
        if probe.returncode:
            raise SystemExit("La demo LAN requiere un adaptador físico con perfil Privado.")

    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    candidates = sorted((q for q in ROOT.glob("_privado_qa_*.bak")
                         if (q / "qa.dump").is_file()), reverse=True)
    active = [q for q in candidates if (q / "demo.activa").is_file()]
    active = [q for q in active if ((q / "demo.activa").read_text().strip() or "8000") == str(http_port)]
    if action == "detener":
        for q in active:
            (q / "demo.detener").touch()
        print("Solicitud de detención enviada." if active else "La demo está detenida.")
        return
    if active:
        raise SystemExit("Ya existe una marca de demo activa. Compruebe el puerto local y su consola.")
    if not candidates:
        raise SystemExit("Ejecute primero scripts/pruebas.py para preparar datos sintéticos.")
    candidates = [q for q in candidates if not (q / "demo.activa").exists() and not (q / "pgdata/postmaster.pid").exists()]
    if not candidates:
        raise SystemExit("No hay una instancia QA libre.")
    q = candidates[0]
    data = q / "pgdata"
    if (data / "postmaster.pid").exists():
        raise SystemExit("El clúster QA elegido está en uso.")
    with socket.socket() as probe:
        probe.bind((host, http_port))
    pgport = port()
    password = (q / "bootstrap.pw").read_text(encoding="ascii").strip()
    os.environ.update(DB_NAME="qa_recuperada", DB_HOST="127.0.0.1", DB_PORT=str(pgport),
                      DB_USER="qa_local", DB_PASSWORD=password, DJANGO_DEBUG="false",
                      DJANGO_SETTINGS_MODULE="App_psm.settings", DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost," + host, DEMO_HTTP_HOST=host, DEMO_HTTP_PORT=str(http_port),
                      DJANGO_SECRET_KEY=secrets.token_urlsafe(64), SENSORES_API_TOKEN=secrets.token_urlsafe(40),
                      PYTHONDONTWRITEBYTECODE="1", DEMO_PRIVATE=str(q))
    marker = q / "demo.activa"
    stop = q / "demo.detener"
    with marker.open("x", encoding="ascii") as handle:
        handle.write(str(http_port))
    started = False
    def ctl(*args):
        subprocess.run([str(PG / "pg_ctl.exe"), "-D", str(data), *args], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        stop.unlink(missing_ok=True)
        ctl("-l", str(q / "postgres.log"), "-o", f"-h 127.0.0.1 -p {pgport}", "-w", "start")
        started = True
        import django
        django.setup()
        from django.db import connection
        from django.contrib.auth import get_user_model
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('data_directory'), current_database()")
            location, name = cursor.fetchone()
            if Path(location).resolve() != data.resolve() or name != "qa_recuperada":
                raise RuntimeError("Destino de demostración incorrecto.")
        users = get_user_model().objects
        login_file = q / "acceso_demo.txt"
        if not login_file.exists():
            if users.filter(username="demo_gerencia").exists():
                raise RuntimeError("Revise la cuenta de demostración existente.")
            demo_password = secrets.token_urlsafe(24)
            with login_file.open("x", encoding="utf-8") as access:
                access.write("Usuario: demo_gerencia\nContraseña: " + demo_password + "\n")
        if not users.filter(username="demo_gerencia").exists():
            demo_password = login_file.read_text(encoding="utf-8").splitlines()[1].split(": ", 1)[1]
            users.create_user(username="demo_gerencia", password=demo_password, rol="GERENTE")
        from django.conf import settings
        from django.core.management import call_command
        settings.STATIC_ROOT = q / "staticfiles"
        call_command("collectstatic", verbosity=0, interactive=False)
        connection.close()
        if not ip.is_loopback:
            (q / "Planta San Miguel.url").write_text(
                f"[InternetShortcut]\nURL=http://{host}:{http_port}/cuentas/login/\n", encoding="ascii")

        # La demo sirve los recursos recolectados y escribe sus medios en la carpeta de QA.
        web_code = """import os
from pathlib import Path
from django.conf import settings
settings.MEDIA_ROOT = Path(os.environ['DEMO_PRIVATE']) / 'media'
settings.STATIC_ROOT = Path(os.environ['DEMO_PRIVATE']) / 'staticfiles'
settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
from App_psm.wsgi import application
from whitenoise import WhiteNoise
from waitress import serve
serve(WhiteNoise(application, root=str(settings.STATIC_ROOT), prefix=settings.STATIC_URL),
      host=os.environ['DEMO_HTTP_HOST'], port=int(os.environ['DEMO_HTTP_PORT']))
"""
        with process([sys.executable, "-B", "-c", web_code], os.environ.copy(), q / "demo_web.log") as web:
            print(f"Demo en http://{host}:{http_port}/cuentas/login/", flush=True)
            if action == "comprobar":
                import http.cookiejar
                import urllib.parse
                import urllib.request
                from piloto_aislado import wait_for
                cookies = http.cookiejar.CookieJar()
                browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))
                url = f"http://{host}:{http_port}/cuentas/login/"
                def ready():
                    try:
                        with browser.open(url, timeout=2) as response:
                            return response.status == 200
                    except OSError:
                        return False
                wait_for(ready)
                csrf = next(c.value for c in cookies if c.name == "csrftoken")
                passwd = login_file.read_text(encoding="utf-8").splitlines()[1].split(": ", 1)[1]
                form = urllib.parse.urlencode(dict(username="demo_gerencia", password=passwd,
                                                    csrfmiddlewaretoken=csrf)).encode()
                with browser.open(url, data=form, timeout=10) as response:
                    from django.urls import reverse
                    panel = urllib.parse.urlsplit(response.geturl()).path
                    if response.status != 200 or panel != reverse("panel_gerente"):
                        raise RuntimeError("Falló el acceso de demostración.")
                if not any(c.name == "sessionid" for c in cookies):
                    raise RuntimeError("La demo no creó una sesión.")
                css = f"http://{host}:{http_port}/static/vendor/bootstrap/5.3.3/dist/css/bootstrap.min.css"
                with browser.open(css, timeout=3) as response:
                    if response.status != 200 or b"--bs-" not in response.read():
                        raise RuntimeError("Falló la carga del CSS local.")
                print("Ingreso por HTTP, panel de gerencia y CSS local aprobados.", flush=True)
                return
            while not stop.exists():
                if web.poll() is not None:
                    raise RuntimeError("El servidor de demostración terminó.")
                time.sleep(0.5)
    finally:
        try:
            if started:
                ctl("-m", "fast", "-w", "stop")
        finally:
            marker.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=["iniciar", "detener", "comprobar"])
    parser.add_argument("--host", default="127.0.0.1", help="IPv4 local del servidor de demostración")
    parser.add_argument("--puerto", type=int, default=8000)
    args = parser.parse_args()
    run(args.accion, args.host, args.puerto)

