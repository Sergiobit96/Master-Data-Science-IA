"""Trae a local (data/raw) lo que el colector ha guardado en el volumen de Railway.

Solo descarga lo que falta o ha cambiado de tamaño (p. ej. el log del día), así que
se puede lanzar tantas veces como se quiera. Usa la CLI de Railway: antes hay que
hacer una vez `railway login` y `railway link` (proyecto y servicio del colector)
dentro de la carpeta del repo.

Uso (desde la raíz del repo):
    python scripts/descargar_railway.py                 # todo lo que falte
    python scripts/descargar_railway.py --desde 2026-12-01   # solo desde ese día
    python scripts/descargar_railway.py --solo-listar   # dice qué bajaría, sin bajarlo
"""
import argparse
import base64
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
from collections import defaultdict
from pathlib import Path

REMOTO = "/data/raw"
LOCAL = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[1] / "data")) / "raw"
LOTE_BYTES = 40 * 1024 * 1024  # tamaño máximo de cada tar que se pasa por ssh
INICIO, FIN = "@@INICIO@@", "@@FIN@@"


def railway(comando_remoto: str, entrada: str = "") -> str:
    """Ejecuta un comando de shell en el contenedor y devuelve lo que imprime entre las marcas.

    Lo que sea largo (listas de ficheros) va por `entrada` (stdin): en Windows la línea
    de comandos no admite más de ~8000 caracteres.
    """
    exe = shutil.which("railway") or sys.exit("No encuentro la CLI de Railway: npm i -g @railway/cli")
    script = f"echo {INICIO}; {comando_remoto}; echo {FIN}"
    # En binario: en modo texto Windows convertiría los \n de stdin en \r\n y tar no
    # encontraría los ficheros
    resultado = subprocess.run(
        [exe, "ssh", "sh", "-c", script], input=entrada.encode(), capture_output=True,
    )
    salida = resultado.stdout.decode("utf-8", errors="replace")
    if INICIO not in salida or FIN not in salida:
        error = resultado.stderr.decode("utf-8", errors="replace")
        sys.exit(f"Falló `railway ssh` (código {resultado.returncode}):\n{error or salida}")
    return salida.split(INICIO, 1)[1].rsplit(FIN, 1)[0]


def listar_remoto() -> dict:
    """{ruta relativa: tamaño} de los ficheros del volumen (sin los .tmp a medio escribir)."""
    salida = railway(f"cd {REMOTO} && find . -type f ! -name '*.tmp' -printf '%s %P\\n'")
    ficheros = {}
    for linea in salida.splitlines():
        partes = linea.strip().split(" ", 1)
        if len(partes) == 2 and partes[0].isdigit():
            ficheros[partes[1]] = int(partes[0])
    return ficheros


def pendientes(remoto: dict, desde: str | None) -> dict:
    faltan = {}
    for ruta, tam in remoto.items():
        if desde:
            fecha = re.search(r"(\d{4}-\d{2}-\d{2})", ruta)
            if fecha and fecha.group(1) < desde:
                continue
        local = LOCAL / ruta
        if not local.exists() or local.stat().st_size != tam:
            faltan[ruta] = tam
    return faltan


def lotes(faltan: dict):
    """Agrupa por carpeta y corta en lotes de ~LOTE_BYTES, para no pasar listas enormes por ssh."""
    por_carpeta = defaultdict(list)
    for ruta in sorted(faltan):
        por_carpeta[str(Path(ruta).parent).replace("\\", "/")].append(ruta)
    lote, tam_lote = [], 0
    for rutas in por_carpeta.values():
        for ruta in rutas:
            lote.append(ruta)
            tam_lote += faltan[ruta]
            if tam_lote >= LOTE_BYTES:
                yield lote
                lote, tam_lote = [], 0
    if lote:
        yield lote


def descargar_lote(rutas: list) -> int:
    # La lista va por stdin (tar -T -), una ruta por línea
    b64 = railway(f"cd {REMOTO} && tar -cf - -T - | base64 -w0", entrada="\n".join(rutas) + "\n")
    datos = base64.b64decode(re.sub(r"[^A-Za-z0-9+/=]", "", b64))
    if not datos:
        sys.exit("tar no devolvió nada desde Railway: revisa que el colector siga en marcha.")
    with tarfile.open(fileobj=io.BytesIO(datos)) as tar:
        tar.extractall(LOCAL, filter="data")
    return len(datos)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--desde", help="solo ficheros de este día (AAAA-MM-DD) en adelante")
    parser.add_argument("--solo-listar", action="store_true", help="muestra qué bajaría y sale")
    args = parser.parse_args()

    print(f"Listando {REMOTO} en Railway...")
    remoto = listar_remoto()
    faltan = pendientes(remoto, args.desde)
    total = sum(faltan.values())
    print(f"En Railway: {len(remoto)} ficheros. Faltan en {LOCAL}: {len(faltan)} ({total / 1e6:.1f} MB)")
    if args.solo_listar or not faltan:
        for ruta in sorted(faltan)[:20]:
            print("  ", ruta)
        return

    bajado = 0
    for n, lote in enumerate(lotes(faltan), 1):
        bajado += descargar_lote(lote)
        print(f"  lote {n}: {len(lote)} ficheros, llevo {bajado / 1e6:.1f} / {total / 1e6:.1f} MB")

    quedan = pendientes(listar_remoto(), args.desde)
    # El log del día y la hora en curso siguen creciendo mientras descargamos: es normal que difieran.
    print(f"Hecho. Datos en {LOCAL}" + (f" ({len(quedan)} ficheros han cambiado mientras tanto)" if quedan else ""))


if __name__ == "__main__":
    main()
