"""Retriever: dada una pregunta, devuelve los chunks más relevantes del índice (solo lo lee, no lo modifica).

Tres modos: solo vectorial, solo léxico (BM25) o híbrido (los dos fusionados con RRF). El híbrido es el modo por defecto.
"""
import os
from dataclasses import replace

import chromadb
from dotenv import load_dotenv

from m2_rag.src import cache, vector_store
from m2_rag.src.embeddings import embed_texts, get_embedding_model
from m2_rag.src.lexical import LexicalIndex
from m2_rag.src.vector_store import SearchHit

load_dotenv()

DEFAULT_TOP_K = 5
CANDIDATES = 10  # cuántos chunks pide cada buscador antes de fusionar (después se recortan a top_k)
RRF_K = 60  # constante de RRF: cuanto más alta, menos pesa el puesto 1 frente al 2
MODES = ("vector", "lexical", "hybrid")


def get_top_k() -> int:
    """Cantidad de chunks a recuperar (variable TOP_K; por defecto 5)."""
    valor = os.getenv("TOP_K", "").strip()
    top_k = int(valor) if valor else DEFAULT_TOP_K
    if top_k <= 0:
        raise ValueError(f"TOP_K debe ser mayor que 0 (es {top_k}).")
    return top_k


def rrf_fuse(rankings: list[list[SearchHit]], k: int = RRF_K) -> list[SearchHit]:
    """Reciprocal Rank Fusion: cada lista aporta 1/(k + puesto) a cada chunk y se suman los aportes.

    Usa solo el puesto (empieza en 1), no el puntaje: el coseno y BM25 tienen escalas incomparables.
    El `score` devuelto es el total RRF (ordinal, cerca de 0,03), no un coseno. Si hay empate, gana el chunk
    que aparece antes en la primera lista (la vectorial, en el modo híbrido).
    """
    totales: dict[str, float] = {}
    chunks: dict[str, SearchHit] = {}
    for ranking in rankings:
        for puesto, hit in enumerate(ranking, start=1):
            totales[hit.chunk_id] = totales.get(hit.chunk_id, 0.0) + 1 / (k + puesto)
            chunks.setdefault(hit.chunk_id, hit)
    orden = sorted(totales, key=lambda chunk_id: -totales[chunk_id])  # sorted es estable: el empate respeta el orden de aparición
    return [replace(chunks[chunk_id], score=totales[chunk_id]) for chunk_id in orden]


def embed_query(question: str, model: str, use_cache: bool = True) -> list[float]:
    """Vector de la pregunta; si ya se calculó antes con el mismo modelo, sale de la caché y no se paga otra llamada."""
    clave = cache.make_key(model, cache.normalize_question(question))
    if use_cache and (guardado := cache.get("embeddings", clave)) is not None:
        return guardado
    vector = embed_texts([question], model).vectors[0]
    if use_cache:
        cache.put("embeddings", clave, vector)
    return vector


def search_with(
    question: str,
    query_vector: list[float] | None,
    coleccion: chromadb.Collection,
    lexical: LexicalIndex,
    top_k: int,
    mode: str,
) -> list[SearchHit]:
    """Aplica el modo de búsqueda con el vector de la pregunta y el índice léxico ya preparados.

    Separado de `retrieve` para que el runner de evals embeba cada pregunta una sola vez y reuse los índices.
    `query_vector` puede ser None solo en el modo léxico.
    """
    if mode not in MODES:
        raise ValueError(f"Modo de búsqueda desconocido: {mode!r}. Opciones: {', '.join(MODES)}.")
    if mode == "lexical":
        return lexical.search(question, top_k)
    if query_vector is None:
        raise ValueError(f"El modo {mode!r} necesita el vector de la pregunta.")
    if mode == "vector":
        return vector_store.search(coleccion, query_vector, top_k)
    candidatos = max(CANDIDATES, top_k)
    return rrf_fuse([vector_store.search(coleccion, query_vector, candidatos), lexical.search(question, candidatos)])[:top_k]


def retrieve(question: str, strategy: str, top_k: int | None = None, mode: str = "hybrid", use_cache: bool = True) -> list[SearchHit]:
    """Los `top_k` chunks más relevantes para la pregunta, según el modo de búsqueda."""
    if mode not in MODES:
        raise ValueError(f"Modo de búsqueda desconocido: {mode!r}. Opciones: {', '.join(MODES)}.")
    modelo = get_embedding_model()
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, modelo)
    vector_pregunta = None if mode == "lexical" else embed_query(question, modelo, use_cache)  # mismo modelo que la ingesta
    return search_with(question, vector_pregunta, coleccion, LexicalIndex.from_collection(coleccion), top_k or get_top_k(), mode)
