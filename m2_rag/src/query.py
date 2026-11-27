"""Servicio de consulta: pregunta -> búsqueda -> LLM -> JSON con citas. Solo lee el índice, nunca lo modifica.

    python -m m2_rag.src.query "¿Hasta qué día del mes puedo cargar una rendición de gastos?" --strategy headers

Por stdout sale únicamente el JSON; los avisos salen por stderr. Códigos de salida: 0 ok, 1 pregunta inválida,
2 falla del servicio (API caída, índice inexistente, etc.).
"""
import argparse
import json
import sys

import openai

from m2_rag.ingest.chunking import STRATEGIES
from m2_rag.src.generator import extract_citations, generate_answer
from m2_rag.src.retriever import retrieve

MAX_QUESTION_CHARS = 1000


class InvalidQuestionError(ValueError):
    """La pregunta está vacía o es demasiado larga; no se reintenta."""


def validate_question(question: str) -> str:
    question = question.strip()
    if not question:
        raise InvalidQuestionError("La pregunta está vacía.")
    if len(question) > MAX_QUESTION_CHARS:
        raise InvalidQuestionError(f"La pregunta supera el máximo de {MAX_QUESTION_CHARS} caracteres.")
    return question


def answer_question(question: str, strategy: str, top_k: int | None = None) -> tuple[dict, list[str]]:
    """Devuelve el JSON del contrato y la lista de citas inventadas (ids que el modelo citó pero no recuperamos)."""
    question = validate_question(question)
    hits = retrieve(question, strategy, top_k)
    respuesta = generate_answer(question, hits)
    citados, inventados = extract_citations(respuesta.text, {hit.chunk_id for hit in hits})

    contrato = {
        "user_question": question,
        "system_answer": respuesta.text,
        "chunks_related": [  # todos los chunks recuperados, del más al menos similar; "cited" marca los que la respuesta cita
            {
                "chunk_id": hit.chunk_id,
                "source": hit.source,
                "section": hit.section,
                "content": hit.text,
                "score": round(hit.score, 4),
                "cited": hit.chunk_id in citados,
            }
            for hit in hits
        ],
    }
    return contrato, inventados


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Responde una pregunta con la documentación interna de Nubbix.")
    parser.add_argument("question", nargs="+", help="la pregunta, entre comillas")
    parser.add_argument("--strategy", required=True, choices=sorted(STRATEGIES), help="índice a consultar")
    parser.add_argument("--top-k", type=int, help="chunks a recuperar (por defecto, la variable TOP_K)")
    opciones = parser.parse_args(args)

    try:
        contrato, inventados = answer_question(" ".join(opciones.question), opciones.strategy, opciones.top_k)
    except InvalidQuestionError as error:
        print(f"[error] Pregunta inválida: {error}", file=sys.stderr)
        return 1
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    if inventados:
        print(f"[aviso] La respuesta cita identificadores que no se recuperaron: {inventados}", file=sys.stderr)
    print(json.dumps(contrato, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
