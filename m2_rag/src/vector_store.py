"""Almacén vectorial: Chroma persistente, con una colección por estrategia de chunking.

La ingesta construye el índice (rebuild_collection + add_chunks); la consulta solo lo lee (open_collection + search).
Los vectores los calculamos nosotros (m2_rag/src/embeddings.py): Chroma nunca calcula embeddings por su cuenta.
"""
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv

from m2_rag.ingest.chunking import Chunk

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PERSIST_DIR = "m2_rag/chroma_db"
COLLECTION_PREFIX = "nubbix"


@dataclass
class SearchHit:
    """Un chunk recuperado, con su similitud coseno contra la consulta (1 = idéntico, 0 = sin relación)."""

    chunk_id: str
    source: str
    section: str
    strategy: str
    text: str
    score: float


def persist_path() -> Path:
    """Carpeta del índice (CHROMA_PERSIST_DIR); una ruta relativa se toma desde la raíz del proyecto."""
    ruta = Path(os.getenv("CHROMA_PERSIST_DIR", "").strip() or DEFAULT_PERSIST_DIR)
    return ruta if ruta.is_absolute() else PROJECT_ROOT / ruta


def get_client(path: Path | None = None) -> chromadb.ClientAPI:
    """Abre (o crea) el índice persistente en disco, sin enviar telemetría."""
    return chromadb.PersistentClient(path=str(path or persist_path()), settings=Settings(anonymized_telemetry=False))


def collection_name(strategy: str) -> str:
    return f"{COLLECTION_PREFIX}_{strategy}"


def rebuild_collection(client: chromadb.ClientAPI, strategy: str, embedding_model: str) -> chromadb.Collection:
    """Borra la colección de la estrategia (si existe) y crea una vacía: la ingesta siempre parte de cero."""
    nombre = collection_name(strategy)
    try:
        client.delete_collection(nombre)
    except chromadb.errors.NotFoundError:
        pass  # primera vez: no había nada que borrar
    return client.create_collection(
        name=nombre,
        embedding_function=None,  # sin modelo propio de Chroma: solo acepta los vectores que le damos
        configuration={"hnsw": {"space": "cosine"}},  # distancia coseno (por defecto sería L2)
        metadata={"strategy": strategy, "embedding_model": embedding_model},  # para detectar un cambio de modelo
    )


def open_collection(client: chromadb.ClientAPI, strategy: str, embedding_model: str) -> chromadb.Collection:
    """Abre una colección ya construida; falla si no existe o si se indexó con otro modelo de embeddings."""
    try:
        coleccion = client.get_collection(collection_name(strategy), embedding_function=None)
    except chromadb.errors.NotFoundError:
        raise ValueError(
            f"No existe el índice de la estrategia {strategy!r}. Ejecutar primero: "
            f"python -m m2_rag.ingest.ingest --strategy {strategy}"
        ) from None
    indexado_con = (coleccion.metadata or {}).get("embedding_model")
    if indexado_con != embedding_model:
        raise ValueError(
            f"El índice {strategy!r} se creó con el modelo {indexado_con!r} pero la consulta usa {embedding_model!r}: "
            "los vectores no son comparables. Volver a ejecutar la ingesta o corregir EMBEDDING_MODEL."
        )
    return coleccion


def add_chunks(coleccion: chromadb.Collection, chunks: list[Chunk], vectors: list[list[float]]) -> None:
    """Guarda cada chunk con su vector, su texto y sus metadatos."""
    if len(chunks) != len(vectors):
        raise ValueError(f"Hay {len(chunks)} chunks pero {len(vectors)} vectores.")
    coleccion.add(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=[c.text for c in chunks],
        metadatas=[{"source": c.source, "section": c.section, "strategy": c.strategy} for c in chunks],
    )


def index_fingerprint(coleccion: chromadb.Collection) -> str:
    """Huella del contenido del índice (ids y textos de los chunks): cambia si el corpus o el chunking cambian.

    Sirve para invalidar la caché de respuestas cuando se vuelve a indexar con contenido distinto. Reindexar el mismo
    corpus con la misma estrategia da la misma huella, así que la caché sigue valiendo.
    """
    datos = coleccion.get(include=["documents"])
    pares = sorted(zip(datos["ids"], datos["documents"]))
    return hashlib.sha256(json.dumps(pares, ensure_ascii=False).encode("utf-8")).hexdigest()


def search(coleccion: chromadb.Collection, query_vector: list[float], top_k: int) -> list[SearchHit]:
    """Los `top_k` chunks más cercanos al vector de la consulta, del más al menos similar."""
    cantidad = min(top_k, coleccion.count())
    if cantidad == 0:
        return []
    r = coleccion.query(
        query_embeddings=[query_vector], n_results=cantidad, include=["documents", "metadatas", "distances"]
    )
    return [
        SearchHit(
            chunk_id=chunk_id,
            source=meta["source"],
            section=meta["section"],
            strategy=meta["strategy"],
            text=texto,
            score=1 - distancia,  # Chroma devuelve distancia coseno (1 - coseno); el contrato pide similitud
        )
        for chunk_id, texto, meta, distancia in zip(r["ids"][0], r["documents"][0], r["metadatas"][0], r["distances"][0])
    ]
