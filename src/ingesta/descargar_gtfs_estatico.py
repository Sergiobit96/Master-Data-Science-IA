"""Descarga el GTFS estático de Renfe Cercanías y archiva cada versión nueva.

Los trip_id cambian entre versiones, así que hay que conservar cada versión con su
fecha para poder cruzar cada captura de tiempo real con el horario vigente ese día.
Solo se guarda una versión nueva si el hash del ZIP cambia respecto a la última.

Uso (pensado para cron, una vez al día):
    python -m src.ingesta.descargar_gtfs_estatico
"""
import io
import logging
import sys
import zipfile

import requests

from src.ingesta.comun import RAW_DIR, USER_AGENT, ahora_utc, escribir_atomico, registrar_evento, sha256

# Comprobad que coincide con la URL que usasteis en la descarga del 04/11
URL_GTFS = "https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip"
FICHEROS_OBLIGATORIOS = {"routes.txt", "trips.txt", "stop_times.txt", "stops.txt"}

DIR_ESTATICO = RAW_DIR / "gtfs_estatico"
log = logging.getLogger("gtfs_estatico")


def hash_ultima_version():
    zips = sorted(DIR_ESTATICO.glob("fecha_descarga=*/*.zip"))
    return sha256(zips[-1].read_bytes()) if zips else None


def validar_zip(contenido: bytes) -> None:
    """Falla si no es un ZIP o si le faltan los ficheros GTFS imprescindibles."""
    with zipfile.ZipFile(io.BytesIO(contenido)) as z:
        faltan = FICHEROS_OBLIGATORIOS - set(z.namelist())
    if faltan:
        raise ValueError(f"Faltan ficheros en el GTFS: {sorted(faltan)}")


def main() -> int:
    momento = ahora_utc()
    evento = {"ts_utc": momento.isoformat(timespec="seconds"), "url": URL_GTFS}
    try:
        respuesta = requests.get(URL_GTFS, headers={"User-Agent": USER_AGENT}, timeout=120)
        respuesta.raise_for_status()
        contenido = respuesta.content
        validar_zip(contenido)
    except (requests.RequestException, zipfile.BadZipFile, ValueError) as error:
        evento.update(resultado="error", detalle=str(error)[:300])
        registrar_evento(DIR_ESTATICO / "_log" / "descargas.jsonl", evento)
        log.error("Descarga fallida: %s", error)
        return 1

    huella = sha256(contenido)
    evento.update(bytes=len(contenido), sha256=huella)
    if huella == hash_ultima_version():
        evento["resultado"] = "sin_cambios"
    else:
        ruta = DIR_ESTATICO / f"fecha_descarga={momento:%Y-%m-%d}" / "fomento_transit.zip"
        escribir_atomico(ruta, contenido)
        evento.update(resultado="guardado", fichero=str(ruta.relative_to(RAW_DIR)))
    registrar_evento(DIR_ESTATICO / "_log" / "descargas.jsonl", evento)
    log.info("GTFS estático: %s", evento["resultado"])
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    sys.exit(main())