"""Crea carpetas privadas para los respaldos y las pruebas en Windows."""
import csv
import os
import subprocess


def restringir_carpeta(carpeta):
    if os.name != "nt":
        carpeta.chmod(0o700)
        return
    who = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], encoding="oem")
    sid = next(csv.reader([who.strip()]))[1]
    subprocess.run(["icacls", str(carpeta), "/inheritance:r", "/grant:r",
                    "*" + sid + ":(OI)(CI)F", "*S-1-5-18:(OI)(CI)F"],
                   check=True, stdout=subprocess.DEVNULL)

