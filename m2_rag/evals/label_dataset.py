"""Calcula los chunks esperados de cada estrategia a partir de la evidencia de cada pregunta.

    python -m m2_rag.evals.label_dataset

Cada pregunta guarda en `evidence` las frases exactas del corpus que respaldan la respuesta. Este script comprueba que
esas frases existan y completa `expected_chunks` por estrategia: son los chunks que contienen la frase completa.
Si una frase queda partida entre dos chunks (pasa con el tamaño fijo), usa los chunks que contienen su inicio o su
final y lo avisa por pantalla para revisarlo a mano. Se puede volver a ejecutar cada vez que cambie el chunking.
"""
import json
import sys
from pathlib import Path

from m2_rag.ingest.chunking import CORPUS_DIR, STRATEGIES, chunk_corpus

DATASET_PATH = Path(__file__).resolve().parent / "dataset.jsonl"
EDGE_CHARS = 30  # si la frase queda partida, se busca por sus primeros y últimos caracteres


def chunks_for_snippet(chunks: list, source: str, snippet: str) -> tuple[list[str], bool]:
    """(ids de los chunks que respaldan la frase, True si hubo que usar el respaldo por partida)."""
    completos = [c.chunk_id for c in chunks if c.source == source and snippet in c.text]
    if completos:
        return completos, False
    puntas = (snippet[:EDGE_CHARS], snippet[-EDGE_CHARS:])
    parciales = [c.chunk_id for c in chunks if c.source == source and any(p in c.text for p in puntas)]
    return parciales, True


def label(rows: list[dict]) -> tuple[list[dict], list[str]]:
    avisos: list[str] = []
    corpus = {path.name: path.read_text(encoding="utf-8") for path in CORPUS_DIR.glob("*.md")}
    for row in rows:
        for e in row["evidence"]:
            if e["snippet"] not in corpus.get(e["source"], ""):
                raise ValueError(f"{row['id']}: la frase no está en {e['source']}: {e['snippet']!r}")
    for strategy in STRATEGIES:
        chunks = chunk_corpus(strategy)
        for row in rows:
            esperados: list[str] = []
            for e in row["evidence"]:
                ids, partida = chunks_for_snippet(chunks, e["source"], e["snippet"])
                if not ids:
                    raise ValueError(f"{row['id']} [{strategy}]: ningún chunk contiene la frase {e['snippet']!r}")
                if partida:
                    avisos.append(f"{row['id']} [{strategy}]: frase partida entre {ids}: {e['snippet'][:50]!r}...")
                esperados += [i for i in ids if i not in esperados]
            row["expected_chunks"][strategy] = esperados
    return rows, avisos


def main() -> int:
    rows = [json.loads(linea) for linea in DATASET_PATH.read_text(encoding="utf-8").splitlines() if linea.strip()]
    try:
        rows, avisos = label(rows)
    except ValueError as error:
        print(f"[error] {error}", file=sys.stderr)
        return 1
    DATASET_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    for aviso in avisos:
        print(f"[aviso] {aviso}", file=sys.stderr)
    print(f"{len(rows)} preguntas etiquetadas en {DATASET_PATH.name}; {len(avisos)} avisos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
