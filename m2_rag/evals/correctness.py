"""Evaluación de corrección: ¿la respuesta dice lo mismo que la respuesta esperada del golden dataset?

    python -m m2_rag.evals.correctness                      # juzga la última corrida de groundedness guardada
    python -m m2_rag.evals.correctness --results m2_rag/evals/results/groundedness_XXXX.json

Complementa al groundedness: una respuesta puede estar 100% respaldada por los fragmentos y aun así no contestar lo que
se preguntó. Reutiliza las respuestas ya generadas en la corrida de groundedness (no vuelve a generar), así que ambas
métricas miden exactamente las mismas respuestas. Veredicto: correct = 1, partial = 0,5, incorrect = 0. Un rechazo a una
pregunta respondible es incorrecto sin llamar al juez. Hace llamadas pagas al juez (gpt-4o-mini).
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Literal

import openai
from pydantic import BaseModel

from m2_rag.evals.groundedness import RESULTS_DIR
from m2_rag.evals.judge import JUDGE_MODEL, ask_judge, load_prompt
from m2_rag.evals.runner import load_dataset

JUDGE_PROMPT = "correctness_judge.yaml"
POINTS = {"correct": 1.0, "partial": 0.5, "incorrect": 0.0}
TAGS = re.compile(r"</?(?:pregunta|respuesta_esperada|respuesta_del_asistente)>", re.IGNORECASE)


class Verdict(BaseModel):
    verdict: Literal["correct", "partial", "incorrect"]
    missing: list[str] = []
    wrong: list[str] = []
    reason: str = ""


def build_judge_message(question: str, expected: str, answer: str) -> str:
    limpio = lambda texto: TAGS.sub("", texto).strip()
    return (f"<pregunta>\n{limpio(question)}\n</pregunta>\n\n<respuesta_esperada>\n{limpio(expected)}\n</respuesta_esperada>\n\n"
            f"<respuesta_del_asistente>\n{limpio(answer)}\n</respuesta_del_asistente>")


def latest_results(directory: Path = RESULTS_DIR) -> Path:
    archivos = sorted(directory.glob("groundedness_*.json"))
    if not archivos:
        raise ValueError("No hay corridas de groundedness guardadas: ejecutar primero python -m m2_rag.evals.groundedness")
    return archivos[-1]


def judge_row(row: dict, question: dict) -> dict:
    """Veredicto de una respuesta. El rechazo a una pregunta respondible es incorrecto y no gasta una llamada."""
    if row["refusal"]:
        verdicto, tokens = Verdict(verdict="incorrect", reason="Rechazó una pregunta que sí tiene respuesta."), 0
    else:
        verdicto, tokens = ask_judge(load_prompt(JUDGE_PROMPT), build_judge_message(question["question"], question["expected_answer"], row["answer"]), Verdict)
    return {"id": row["id"], "type": row["type"], "answer": row["answer"], "expected_answer": question["expected_answer"],
            **verdicto.model_dump(), "points": POINTS[verdicto.verdict], "judge_tokens": tokens}


def summarize(filas: list[dict]) -> dict:
    n = len(filas)
    return {
        "n": n,
        "score": sum(f["points"] for f in filas) / n,
        "correct": sum(f["verdict"] == "correct" for f in filas),
        "partial": sum(f["verdict"] == "partial" for f in filas),
        "incorrect": sum(f["verdict"] == "incorrect" for f in filas),
    }


def print_report(titulo: str, filas: list[dict]) -> None:
    r = summarize(filas)
    print(f"\n== {titulo} ==")
    print(f"  corrección media {r['score']:.3f} | correctas {r['correct']}/{r['n']} | parciales {r['partial']} | incorrectas {r['incorrect']}")
    por_tipo = defaultdict(list)
    for f in filas:
        por_tipo[f["type"]].append(f)
    for tipo, grupo in sorted(por_tipo.items()):
        g = summarize(grupo)
        print(f"    {tipo:12} n={g['n']:<2} corrección {g['score']:.3f}  ({g['correct']} correctas)")
    for f in filas:
        if f["verdict"] != "correct":
            detalle = " | ".join(f["missing"] + f["wrong"]) or f["reason"]
            print(f"    ✗ {f['id']} ({f['type']}) {f['verdict']}: {detalle}")


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Juzga si las respuestas coinciden con la respuesta esperada.")
    parser.add_argument("--results", type=Path, help="archivo de groundedness a juzgar (por defecto, el más reciente)")
    opciones = parser.parse_args(args)

    try:
        origen = opciones.results or latest_results()
        corrida = json.loads(origen.read_text(encoding="utf-8"))
        preguntas = {q["id"]: q for q in load_dataset()}
        print(f"Corrección de {origen.name}, juez {JUDGE_MODEL}")
        guardado = {"date": datetime.now().isoformat(timespec="seconds"), "source": origen.name, "judge": JUDGE_MODEL, "combos": {}}
        for combo, filas_origen in corrida["combos"].items():
            filas = []
            for row in filas_origen:
                filas.append(judge_row(row, preguntas[row["id"]]))
                print(f"  {combo} {row['id']} {filas[-1]['verdict']}", file=sys.stderr, flush=True)
            guardado["combos"][combo] = filas
            print_report(combo, filas)
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 1

    destino = RESULTS_DIR / f"correctness_{datetime.now():%Y%m%d_%H%M%S}.json"
    destino.write_text(json.dumps(guardado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nCorrida guardada en {destino.relative_to(Path(__file__).resolve().parents[2])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
