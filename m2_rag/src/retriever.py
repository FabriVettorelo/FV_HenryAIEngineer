"""Retriever: dada una pregunta, devuelve los chunks más relevantes del índice (solo lo lee, no lo modifica).

Por ahora solo búsqueda vectorial; la búsqueda léxica y la fusión híbrida se suman en los pasos 9 y 10.
"""
import os

from dotenv import load_dotenv

from m2_rag.src import vector_store
from m2_rag.src.embeddings import embed_texts, get_embedding_model
from m2_rag.src.vector_store import SearchHit

load_dotenv()

DEFAULT_TOP_K = 5


def get_top_k() -> int:
    """Cantidad de chunks a recuperar (variable TOP_K; por defecto 5)."""
    valor = os.getenv("TOP_K", "").strip()
    top_k = int(valor) if valor else DEFAULT_TOP_K
    if top_k <= 0:
        raise ValueError(f"TOP_K debe ser mayor que 0 (es {top_k}).")
    return top_k


def retrieve(question: str, strategy: str, top_k: int | None = None) -> list[SearchHit]:
    """Búsqueda vectorial: convierte la pregunta en un vector (mismo modelo que la ingesta) y busca los más cercanos."""
    modelo = get_embedding_model()
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, modelo)
    vector_pregunta = embed_texts([question], modelo).vectors[0]
    return vector_store.search(coleccion, vector_pregunta, top_k or get_top_k())
