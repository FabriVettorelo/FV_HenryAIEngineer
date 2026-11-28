"""Evaluación de groundedness: ¿cada afirmación de la respuesta está respaldada por los chunks recuperados?

    python -m m2_rag.evals.groundedness                                    # las 3 combinaciones elegidas
    python -m m2_rag.evals.groundedness --strategies headers --modes hybrid --limit 5   # prueba chica

Por cada pregunta respondible: recupera los chunks, genera la respuesta (como en producción) y un segundo llamado a un
LLM juez la divide en afirmaciones y marca cuáles no están respaldadas. Puntaje de la respuesta = afirmaciones
respaldadas / afirmaciones totales (lo calcula el código, no el juez). Hace llamadas pagas a la API de OpenAI y guarda
cada corrida completa en m2_rag/evals/results/ para poder leer los fallos.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import openai
from pydantic import BaseModel

from m2_rag.evals.judge import JUDGE_MODEL, ask_judge, load_prompt
from m2_rag.evals.runner import load_dataset
from m2_rag.ingest.chunking import STRATEGIES
from m2_rag.src import vector_store
from m2_rag.src.embeddings import embed_texts, get_embedding_model
from m2_rag.src.generator import (
    DEFAULT_PROMPT_VERSION, PROMPT_FILES, REFUSAL_MESSAGE, extract_citations, generate_answer, load_prompt_version,
)
from m2_rag.src.lexical import LexicalIndex
from m2_rag.src.retriever import MODES, get_top_k, search_with
from m2_rag.src.vector_store import SearchHit

JUDGE_PROMPT = "groundedness_judge.yaml"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEFAULT_COMBOS = [("headers", "hybrid"), ("headers", "vector"), ("fixed", "hybrid")]  # empatadas o mejores en retrieval
TAGS = re.compile(r"</?(?:pregunta|fragmentos|respuesta)>", re.IGNORECASE)


class Claim(BaseModel):
    claim: str
    supported: bool
    reason: str = ""


class Verdict(BaseModel):
    claims: list[Claim]


def build_judge_message(question: str, answer: str, hits: list[SearchHit]) -> str:
    """Fragmentos, pregunta y respuesta en bloques separados; las etiquetas que traigan los textos se eliminan."""
    fragmentos = "\n\n".join(f"[{h.chunk_id}]\n{TAGS.sub('', h.text)}" for h in hits)
    return (f"<fragmentos>\n{fragmentos}\n</fragmentos>\n\n<pregunta>\n{TAGS.sub('', question).strip()}\n</pregunta>\n\n"
            f"<respuesta>\n{TAGS.sub('', answer).strip()}\n</respuesta>")


def groundedness_score(verdict: Verdict) -> float | None:
    """Fracción de afirmaciones respaldadas; None si la respuesta no afirma nada (por ejemplo, un rechazo)."""
    if not verdict.claims:
        return None
    return sum(c.supported for c in verdict.claims) / len(verdict.claims)


def is_refusal(answer: str) -> bool:
    return answer.strip().startswith(REFUSAL_MESSAGE.rstrip("."))


def judge(question: str, answer: str, hits: list[SearchHit]) -> tuple[Verdict, int]:
    """Una llamada al juez de groundedness. Devuelve el veredicto y los tokens usados."""
    return ask_judge(load_prompt(JUDGE_PROMPT), build_judge_message(question, answer, hits), Verdict)


def evaluate_combo(strategy: str, mode: str, questions: list[dict], vectors: dict, k: int, system_prompt: str) -> list[dict]:
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, get_embedding_model())
    lexical = LexicalIndex.from_collection(coleccion)
    filas = []
    for q in questions:
        hits = search_with(q["question"], vectors.get(q["id"]), coleccion, lexical, k, mode)
        respuesta = generate_answer(q["question"], hits, system_prompt)
        citados, inventados = extract_citations(respuesta.text, {h.chunk_id for h in hits})
        veredicto, tokens = judge(q["question"], respuesta.text, hits)
        filas.append({
            "id": q["id"], "type": q["type"], "answer": respuesta.text, "retrieved": [h.chunk_id for h in hits],
            "cited": citados, "invented_citations": inventados, "refusal": is_refusal(respuesta.text),
            "claims": [c.model_dump() for c in veredicto.claims], "score": groundedness_score(veredicto),
            "judge_tokens": tokens,
        })
        print(f"  {strategy}/{mode} {q['id']} score={filas[-1]['score']}", file=sys.stderr, flush=True)
    return filas


def evaluate_refusals(strategy: str, mode: str, questions: list[dict], vectors: dict, k: int, system_prompt: str) -> list[dict]:
    """Preguntas sin respuesta en el corpus (answerable: false): la respuesta correcta es el rechazo exacto."""
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, get_embedding_model())
    lexical = LexicalIndex.from_collection(coleccion)
    filas = []
    for q in questions:
        hits = search_with(q["question"], vectors.get(q["id"]), coleccion, lexical, k, mode)
        respuesta = generate_answer(q["question"], hits, system_prompt)
        filas.append({"id": q["id"], "type": q["type"], "answer": respuesta.text, "correct_refusal": is_refusal(respuesta.text)})
        print(f"  {strategy}/{mode} {q['id']} (sin respuesta) rechazo={filas[-1]['correct_refusal']}", file=sys.stderr, flush=True)
    return filas


def summarize(filas: list[dict]) -> dict:
    con_puntaje = [f for f in filas if f["score"] is not None]
    return {
        "n": len(filas),
        "graded": len(con_puntaje),
        "groundedness": sum(f["score"] for f in con_puntaje) / len(con_puntaje) if con_puntaje else None,
        "fully_grounded": sum(f["score"] == 1 for f in con_puntaje) / len(con_puntaje) if con_puntaje else None,
        "false_refusals": sum(f["refusal"] for f in filas),
        "invented_citations": sum(len(f["invented_citations"]) for f in filas),
    }


def print_report(titulo: str, filas: list[dict], rechazos: list[dict]) -> None:
    resumen = summarize(filas)
    print(f"\n== {titulo} ==")
    if resumen["groundedness"] is None:
        print("  sin respuestas evaluables")
        return
    print(f"  groundedness medio {resumen['groundedness']:.3f} | respuestas 100% respaldadas {resumen['fully_grounded']:.0%} "
          f"({resumen['graded']} evaluadas) | rechazos indebidos {resumen['false_refusals']} | "
          f"citas inventadas {resumen['invented_citations']}")
    por_tipo = defaultdict(list)
    for f in filas:
        por_tipo[f["type"]].append(f)
    for tipo, grupo in sorted(por_tipo.items()):
        r = summarize(grupo)
        medio = "  -  " if r["groundedness"] is None else f"{r['groundedness']:.3f}"
        print(f"    {tipo:12} n={r['n']:<2} groundedness {medio}")
    correctos = sum(r["correct_refusal"] for r in rechazos)
    print(f"  rechazo correcto en preguntas sin respuesta: {correctos}/{len(rechazos)}"
          + "".join(f"  ✗ {r['id']} respondió: {r['answer'][:90]!r}" for r in rechazos if not r["correct_refusal"]))
    for f in filas:
        sin_respaldo = [c["claim"] for c in f["claims"] if not c["supported"]]
        if sin_respaldo:
            print(f"    ✗ {f['id']} ({f['type']}): sin respaldo -> {' | '.join(sin_respaldo)}")


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evalúa si las respuestas están respaldadas por los chunks recuperados.")
    parser.add_argument("--strategies", nargs="+", choices=sorted(STRATEGIES))
    parser.add_argument("--modes", nargs="+", choices=MODES)
    parser.add_argument("--k", type=int, help="chunks por consulta (por defecto, la variable TOP_K)")
    parser.add_argument("--prompt", choices=sorted(PROMPT_FILES), default=DEFAULT_PROMPT_VERSION, help="versión del prompt del generador")
    parser.add_argument("--limit", type=int, help="evalúa solo las primeras N preguntas (para pruebas chicas)")
    opciones = parser.parse_args(args)

    if opciones.strategies or opciones.modes:
        combos = [(s, m) for s in (opciones.strategies or sorted(STRATEGIES)) for m in (opciones.modes or MODES)]
    else:
        combos = DEFAULT_COMBOS

    try:
        k = opciones.k or get_top_k()
        dataset = load_dataset()
        preguntas = [q for q in dataset if q["answerable"]][: opciones.limit]
        sin_respuesta = [q for q in dataset if not q["answerable"]][: opciones.limit]
        resultado = embed_texts([q["question"] for q in preguntas + sin_respuesta])
        vectors = {q["id"]: v for q, v in zip(preguntas + sin_respuesta, resultado.vectors)}
        system_prompt = load_prompt_version(opciones.prompt)
        print(f"Groundedness sobre {len(preguntas)} preguntas (+{len(sin_respuesta)} sin respuesta), k = {k}, "
              f"prompt del generador {opciones.prompt}, juez {JUDGE_MODEL}")
        guardado = {"date": datetime.now().isoformat(timespec="seconds"), "k": k, "judge": JUDGE_MODEL,
                    "generation_prompt": opciones.prompt, "combos": {}, "refusals": {}}
        for strategy, mode in combos:
            filas = evaluate_combo(strategy, mode, preguntas, vectors, k, system_prompt)
            rechazos = evaluate_refusals(strategy, mode, sin_respuesta, vectors, k, system_prompt)
            guardado["combos"][f"{strategy}/{mode}"] = filas
            guardado["refusals"][f"{strategy}/{mode}"] = rechazos
            print_report(f"{strategy} / {mode}", filas, rechazos)
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    RESULTS_DIR.mkdir(exist_ok=True)
    destino = RESULTS_DIR / f"groundedness_{datetime.now():%Y%m%d_%H%M%S}.json"
    destino.write_text(json.dumps(guardado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nCorrida guardada en {destino.relative_to(Path(__file__).resolve().parents[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
