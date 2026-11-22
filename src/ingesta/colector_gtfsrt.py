"""Colector continuo de los feeds GTFS-RT de Renfe (capa raw).

Cada INTERVALO_S segundos descarga los feeds configurados y guarda cada respuesta
que haya cambiado, sin modificarla, comprimida con gzip. Todos los intentos
(guardados, sin cambios o con error) se registran en un log JSONL diario para
poder calcular después el tiempo de actividad y los huecos de captura.

Uso:
    python -m src.ingesta.colector_gtfsrt            # bucle continuo
    python -m src.ingesta.colector_gtfsrt --una-vez  # una sola pasada (pruebas)
"""
import argparse
import gzip
import logging
import signal
import time

import requests

from src.ingesta.comun import RAW_DIR, USER_AGENT, ahora_utc, escribir_atomico, registrar_evento, sha256

FEEDS = {
    "trip_updates": "https://gtfsrt.renfe.com/trip_updates.pb",
    "alerts": "https://gtfsrt.renfe.com/alerts.pb",
}
INTERVALO_S = 20  # según la ficha de Renfe, los feeds se actualizan cada 20 s
TIMEOUT_S = 15    # menor que el intervalo, para que una petición colgada no se solape con la siguiente

DIR_GTFSRT = RAW_DIR / "gtfsrt"
log = logging.getLogger("colector_gtfsrt")

_parar = False


def _pedir_parada(signum, frame):
    """systemd envía SIGTERM al parar el servicio: acabamos la vuelta actual y salimos."""
    global _parar
    _parar = True


def capturar_feed(sesion, nombre, url, ultimo_hash):
    """Descarga un feed y lo guarda si ha cambiado. Devuelve (evento_para_log, hash_actual)."""
    momento = ahora_utc()
    evento = {"ts_utc": momento.isoformat(timespec="seconds"), "feed": nombre}

    try:
        respuesta = sesion.get(url, timeout=TIMEOUT_S)
        evento["http_status"] = respuesta.status_code
        respuesta.raise_for_status()
    except requests.RequestException as error:
        evento.update(resultado="error", detalle=str(error)[:300])
        return evento, ultimo_hash

    contenido = respuesta.content
    huella = sha256(contenido)
    evento.update(bytes=len(contenido), sha256=huella)

    if not contenido:
        evento["resultado"] = "vacio"
        return evento, ultimo_hash
    if huella == ultimo_hash:
        evento["resultado"] = "sin_cambios"
        return evento, ultimo_hash

    ruta = (
        DIR_GTFSRT / nombre
        / f"fecha={momento:%Y-%m-%d}" / f"hora={momento:%H}"
        / f"{nombre}_{momento:%Y%m%dT%H%M%SZ}.pb.gz"
    )
    escribir_atomico(ruta, gzip.compress(contenido))
    evento.update(resultado="guardado", fichero=str(ruta.relative_to(RAW_DIR)))
    return evento, huella


def ruta_log_del_dia():
    return DIR_GTFSRT / "_log" / f"capturas_{ahora_utc():%Y-%m-%d}.jsonl"


def ejecutar(una_vez=False):
    signal.signal(signal.SIGTERM, _pedir_parada)
    signal.signal(signal.SIGINT, _pedir_parada)

    sesion = requests.Session()
    sesion.headers["User-Agent"] = USER_AGENT
    # Solo en memoria: tras un reinicio, la primera captura se guarda aunque coincida
    # con la última del disco. Es como mucho un duplicado por reinicio y se elimina en silver.
    ultimos_hashes = {nombre: None for nombre in FEEDS}

    log.info("Colector iniciado. Datos en %s, intervalo %ss", DIR_GTFSRT, INTERVALO_S)
    while not _parar:
        inicio_vuelta = time.monotonic()
        for nombre, url in FEEDS.items():
            evento, ultimos_hashes[nombre] = capturar_feed(sesion, nombre, url, ultimos_hashes[nombre])
            registrar_evento(ruta_log_del_dia(), evento)
            if evento["resultado"] == "error":
                log.warning("Error en %s: %s", nombre, evento.get("detalle"))
        if una_vez:
            break
        # Cadencia fija: descontamos lo que tardaron las descargas
        time.sleep(max(0.0, INTERVALO_S - (time.monotonic() - inicio_vuelta)))
    log.info("Colector detenido")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--una-vez", action="store_true", help="hace una sola pasada y termina")
    ejecutar(una_vez=parser.parse_args().una_vez)