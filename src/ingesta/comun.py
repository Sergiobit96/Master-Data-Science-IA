"""Utilidades compartidas por los scripts de ingesta de la capa raw."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

# La carpeta de datos se puede cambiar con DATA_DIR para no depender de rutas locales.
# Por defecto: <raíz del repo>/data
DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
RAW_DIR = DATA_DIR / "raw"

# Nos identificamos ante Renfe: es buena práctica al consumir APIs públicas de forma continua.
USER_AGENT = "evolve-tfm-cercanias/0.1 (proyecto academico)"


def ahora_utc() -> datetime:
    return datetime.now(timezone.utc)


def sha256(contenido: bytes) -> str:
    return hashlib.sha256(contenido).hexdigest()


def escribir_atomico(ruta: Path, contenido: bytes) -> None:
    """Escribe en un .tmp y renombra, para no dejar ficheros a medias si el proceso muere."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_bytes(contenido)
    os.replace(tmp, ruta)


def registrar_evento(ruta_log: Path, evento: dict) -> None:
    """Añade una línea JSON al log de capturas (una línea por intento)."""
    ruta_log.parent.mkdir(parents=True, exist_ok=True)
    with ruta_log.open("a", encoding="utf-8") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")