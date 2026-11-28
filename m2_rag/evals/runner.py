"""Runner de evals de retrieval: compara estrategias de chunking y modos de búsqueda sobre el golden dataset.

    python -m m2_rag.evals.runner                          # retrieval: todas las estrategias y modos, k = TOP_K
    python -m m2_rag.evals.runner --modes lexical          # solo léxico: gratis, no llama a ninguna API
    python -m m2_rag.evals.runner --strategies headers --modes vector hybrid --k 3 --details
    python -m m2_rag.evals.runner --generation             # además: groundedness y rechazo correcto (llama al LLM)
    python -m m2_rag.evals.runner --generation --correctness   # además: corrección contra la respuesta esperada

Retrieval y generación se miden por separado. Retrieval (esta parte) mira solo qué chunks se recuperan, sin llamar al
LLM; las preguntas con `answerable: false` no tienen chunk esperado y quedan fuera de esas métricas. Los modos vector e
hybrid embeben las preguntas con la API de OpenAI: un solo pedido, fracciones de centavo.
Con `--generation` se corre además la etapa de generación (m2_rag/evals/groundedness.py y, con `--correctness`,
m2_rag/evals/correctness.py) sobre las mismas estrategias; por defecto solo con la búsqueda híbrida, que es la elegida.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import openai

from m2_rag.evals.retrieval_metrics import score_question
from m2_rag.ingest.chunking import STRATEGIES
from m2_rag.src import vector_store
from m2_rag.src.embeddings import embed_texts, estimate_embedding_cost, get_embedding_model
from m2_rag.src.lexical import LexicalIndex
from m2_rag.src.retriever import MODES, get_top_k, search_with

DATASET_PATH = Path(__file__).resolve().parent / "dataset.jsonl"
METRICS = ("precision", "recall", "hit", "mrr")


def load_dataset(path: Path = DATASET_PATH) -> list[dict]:
    return [json.loads(linea) for linea in path.read_text(encoding="utf-8").splitlines() if linea.strip()]


def average(scores: list[dict[str, float]]) -> dict[str, float]:
    return {m: sum(s[m] for s in scores) / len(scores) for m in METRICS}


def evaluate(strategy: str, mode: str, questions: list[dict], vectors: dict[str, list[float]], k: int) -> list[dict]:
    """Una fila por pregunta respondible: ids recuperados y métricas contra los chunks esperados de la estrategia."""
    modelo = get_embedding_model()
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, modelo)
    lexical = LexicalIndex.from_collection(coleccion)
    filas = []
    for q in questions:
        hits = search_with(q["question"], vectors.get(q["id"]), coleccion, lexical, k, mode)
        recuperados = [h.chunk_id for h in hits]
        esperados = q["expected_chunks"][strategy]
        filas.append({"id": q["id"], "type": q["type"], "retrieved": recuperados, "expected": esperados,
                      **score_question(recuperados, esperados, k)})
    return filas


def print_table(titulo: str, filas_por_grupo: dict[str, list[dict]]) -> None:
    print(f"\n{titulo}")
    print(f"  {'':14}{'n':>3}  {'precision':>9} {'recall':>7} {'hit':>5} {'mrr':>6}")
    for grupo, filas in filas_por_grupo.items():
        m = average(filas)
        print(f"  {grupo:14}{len(filas):>3}  {m['precision']:>9.3f} {m['recall']:>7.3f} {m['hit']:>5.2f} {m['mrr']:>6.3f}")


def print_details(filas: list[dict]) -> None:
    """Las preguntas donde el primer resultado correcto no es el 1.º (o no aparece)."""
    for f in filas:
        if f["mrr"] < 1:
            corto = lambda ids: " ".join(i.replace("finance_processes.md_", "fin").replace("hr_policies.md_", "hr").replace("it_manual.md_", "it") for i in ids)
            print(f"    {f['id']} {f['type']:10} mrr={f['mrr']:.2f}  esperados: {corto(f['expected'])}  |  recuperados: {corto(f['retrieved'])}")


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evalúa el retrieval contra el golden dataset.")
    parser.add_argument("--strategies", nargs="+", choices=sorted(STRATEGIES), default=sorted(STRATEGIES))
    parser.add_argument("--modes", nargs="+", choices=MODES, help="búsquedas a evaluar (retrieval: todas; generación: hybrid)")
    parser.add_argument("--k", type=int, help="chunks por consulta (por defecto, la variable TOP_K)")
    parser.add_argument("--details", action="store_true", help="lista las preguntas donde el 1.º resultado no es correcto")
    parser.add_argument("--generation", action="store_true", help="evalúa también la generación (groundedness y rechazo correcto)")
    parser.add_argument("--correctness", action="store_true", help="con --generation, juzga también la corrección de las respuestas")
    opciones = parser.parse_args(args)
    if opciones.correctness and not opciones.generation:
        parser.error("--correctness necesita --generation")
    modos_retrieval = opciones.modes or list(MODES)

    try:
        k = opciones.k or get_top_k()
        todas = load_dataset()
        respondibles = [q for q in todas if q["answerable"]]
        vectors: dict[str, list[float]] = {}
        if any(m != "lexical" for m in modos_retrieval):
            resultado = embed_texts([q["question"] for q in respondibles])  # un único pedido para todas las preguntas
            vectors = {q["id"]: v for q, v in zip(respondibles, resultado.vectors)}
            costo = estimate_embedding_cost(resultado.model, resultado.total_tokens)
            print(f"[info] Embeddings de {len(respondibles)} preguntas: {resultado.total_tokens} tokens, "
                  f"costo estimado US$ {costo:.6f}" if costo is not None else f"[info] {resultado.total_tokens} tokens", file=sys.stderr)

        print(f"Retrieval sobre {len(respondibles)} preguntas respondibles (de {len(todas)}), k = {k}")
        for strategy in opciones.strategies:
            for mode in modos_retrieval:
                filas = evaluate(strategy, mode, respondibles, vectors, k)
                por_tipo: dict[str, list[dict]] = defaultdict(list)
                for f in filas:
                    por_tipo[f["type"]].append(f)
                print_table(f"== {strategy} / {mode} ==", {"GLOBAL": filas, **dict(sorted(por_tipo.items()))})
                if opciones.details:
                    print_details(filas)
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    if opciones.generation:
        return run_generation(opciones, k)
    return 0


def run_generation(opciones: argparse.Namespace, k: int) -> int:
    """Etapa de generación sobre las mismas estrategias y el mismo k (importa tarde: groundedness usa este módulo)."""
    from m2_rag.evals import correctness, groundedness

    print("\n##### Generación #####")
    argumentos = ["--strategies", *opciones.strategies, "--modes", *(opciones.modes or ["hybrid"]), "--k", str(k)]
    codigo = groundedness.main(argumentos)
    if codigo == 0 and opciones.correctness:
        print("\n##### Corrección #####")
        codigo = correctness.main([])  # juzga la corrida de groundedness que se acaba de guardar
    return codigo


if __name__ == "__main__":
    sys.exit(main())
