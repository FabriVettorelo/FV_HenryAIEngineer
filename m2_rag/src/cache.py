"""Caché en disco: guarda resultados caros (embeddings de preguntas, respuestas completas) para no pagarlos dos veces.

Cada entrada es un archivo JSON dentro de `m2_rag/cache/<espacio>/<hash>.json`; para vaciar la caché basta con borrar la carpeta.
La clave es el hash de todo lo que puede cambiar el resultado (pregunta, modelo, prompt, índice...): si algo de eso cambia,
la clave cambia y la entrada vieja simplemente deja de usarse, así que nunca se sirve una respuesta desactualizada.

Variables de entorno: CACHE_ENABLED (por defecto activa; "false" o "0" la apaga) y CACHE_DIR (carpeta; por defecto m2_rag/cache).
"""
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_DIR = "m2_rag/cache"


def is_enabled() -> bool:
    return os.getenv("CACHE_ENABLED", "").strip().lower() not in {"false", "0", "no", "off"}


def cache_path() -> Path:
    ruta = Path(os.getenv("CACHE_DIR", "").strip() or DEFAULT_CACHE_DIR)
    return ruta if ruta.is_absolute() else PROJECT_ROOT / ruta


def normalize_question(question: str) -> str:
    """Minúsculas y espacios colapsados: '¿Cuándo  cobro?' y '¿cuándo cobro?' comparten entrada."""
    return " ".join(question.casefold().split())


def make_key(*parts: Any) -> str:
    """Hash estable de las partes que determinan el resultado."""
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def get(namespace: str, key: str) -> Any | None:
    """El valor guardado, o None si no existe, está dañado o la caché está apagada."""
    if not is_enabled():
        return None
    try:
        return json.loads((cache_path() / namespace / f"{key}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None  # archivo inexistente o a medio escribir: se trata como si no estuviera


def put(namespace: str, key: str, value: Any) -> None:
    """Guarda el valor. Escribe a un archivo temporal y lo renombra, para que nunca quede un JSON a medias."""
    if not is_enabled():
        return
    carpeta = cache_path() / namespace
    carpeta.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(dir=carpeta, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False)
    os.replace(temporal, carpeta / f"{key}.json")
