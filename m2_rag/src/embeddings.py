"""Cliente de embeddings: convierte textos en vectores.

Regla: el MISMO modelo para indexar y para consultar. Los vectores de modelos distintos no son comparables.
"""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

from common.clients.openai_client import create_openai_client

load_dotenv()  # carga las variables del .env en el entorno

DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"
MAX_TEXTS_PER_CALL = 100  # los textos se mandan por lotes, para no armar pedidos enormes

# Precio de lista en USD por millón de tokens (developers.openai.com/api/docs/models, consultado el 2026-11-27).
EMBEDDING_PRICE_PER_1M_TOKENS = {"text-embedding-3-small": 0.02}


@dataclass
class EmbeddingResult:
    """Vectores (en el mismo orden que los textos), modelo usado y tokens consumidos."""

    model: str
    vectors: list[list[float]]
    total_tokens: int


def get_embedding_model() -> str:
    """Modelo de la variable EMBEDDING_MODEL; si no está definida, usa el valor por defecto."""
    return os.getenv("EMBEDDING_MODEL", "").strip() or DEFAULT_EMBEDDING_MODEL


def estimate_embedding_cost(model: str, total_tokens: int) -> float | None:
    """Costo estimado en USD a precio de lista; None si no tenemos el precio documentado de ese modelo."""
    precio = EMBEDDING_PRICE_PER_1M_TOKENS.get(model)
    return None if precio is None else total_tokens * precio / 1_000_000


def embed_texts(texts: list[str], model: str | None = None) -> EmbeddingResult:
    """Convierte cada texto en un vector. Hace una llamada a la API de OpenAI por cada lote de hasta 100 textos."""
    if any(not texto.strip() for texto in texts):
        raise ValueError("No se puede calcular el embedding de un texto vacío.")
    model = model or get_embedding_model()
    if not texts:
        return EmbeddingResult(model=model, vectors=[], total_tokens=0)

    client = create_openai_client()
    vectors: list[list[float]] = []
    total_tokens = 0
    for inicio in range(0, len(texts), MAX_TEXTS_PER_CALL):
        respuesta = client.embeddings.create(model=model, input=texts[inicio : inicio + MAX_TEXTS_PER_CALL])
        ordenados = sorted(respuesta.data, key=lambda item: item.index)  # no asumimos que la API devuelve el orden
        vectors.extend(item.embedding for item in ordenados)
        total_tokens += respuesta.usage.total_tokens
    return EmbeddingResult(model=model, vectors=vectors, total_tokens=total_tokens)
