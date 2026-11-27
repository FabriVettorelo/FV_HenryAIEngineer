"""Ingesta: corpus -> chunks -> embeddings -> índice de Chroma. Un comando por estrategia.

    python -m m2_rag.ingest.ingest --strategy headers
    python -m m2_rag.ingest.ingest --strategy fixed

Es la única parte que escribe el índice; la consulta solo lo lee. Gasta tokens de embeddings (centavos o menos).
"""
import argparse
import sys
import time

import openai

from m2_rag.ingest.chunking import STRATEGIES, chunk_corpus
from m2_rag.src import vector_store
from m2_rag.src.embeddings import embed_texts, estimate_embedding_cost, get_embedding_model


def ingest(strategy: str, client=None, model: str | None = None) -> dict:
    """Indexa todo el corpus con una estrategia y devuelve un resumen de lo que hizo."""
    inicio = time.perf_counter()
    chunks = chunk_corpus(strategy)
    if not chunks:
        raise ValueError("El corpus no produjo ningún chunk: revisar m2_rag/data/corpus/.")

    # Primero se calculan TODOS los embeddings. Si la API falla acá, el índice anterior queda intacto.
    embeddings = embed_texts([c.text for c in chunks], model or get_embedding_model())

    client = client or vector_store.get_client()
    coleccion = vector_store.rebuild_collection(client, strategy, embeddings.model)  # recién ahora se borra lo viejo
    vector_store.add_chunks(coleccion, chunks, embeddings.vectors)

    return {
        "strategy": strategy,
        "chunks": coleccion.count(),
        "model": embeddings.model,
        "dimensions": len(embeddings.vectors[0]),
        "tokens": embeddings.total_tokens,
        "cost_usd": estimate_embedding_cost(embeddings.model, embeddings.total_tokens),
        "seconds": time.perf_counter() - inicio,
    }


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Indexa el corpus de Nubbix en Chroma con una estrategia de chunking.")
    parser.add_argument("--strategy", required=True, choices=sorted(STRATEGIES), help="estrategia de chunking")
    opciones = parser.parse_args(args)

    try:
        resumen = ingest(opciones.strategy)
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    costo = "sin precio documentado" if resumen["cost_usd"] is None else f"US$ {resumen['cost_usd']:.6f}"
    print(f"Estrategia : {resumen['strategy']}")
    print(f"Chunks     : {resumen['chunks']} indexados en la colección '{vector_store.collection_name(resumen['strategy'])}'")
    print(f"Embeddings : {resumen['model']} ({resumen['dimensions']} dimensiones)")
    print(f"Tokens     : {resumen['tokens']} (costo estimado a precio de lista: {costo})")
    print(f"Índice     : {vector_store.persist_path()}")
    print(f"Tiempo     : {resumen['seconds']:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
