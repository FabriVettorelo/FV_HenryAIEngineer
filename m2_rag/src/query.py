"""Servicio de consulta: pregunta -> búsqueda -> LLM -> JSON con citas. Solo lee el índice, nunca lo modifica.

    python -m m2_rag.src.query "¿Hasta qué día del mes puedo cargar una rendición de gastos?"

Por defecto usa el índice `headers` y la búsqueda híbrida (los elegidos con el golden dataset); se cambian con
`--strategy {headers,fixed}` y `--mode {hybrid,vector,lexical}`.

Por stdout sale únicamente el JSON; los avisos salen por stderr. Códigos de salida: 0 ok, 1 pregunta inválida,
2 falla del servicio (API caída, índice inexistente, etc.).

Una pregunta repetida (misma estrategia, modo, prompt, modelo e índice) se responde desde la caché sin llamar a ninguna API;
`--no-cache` fuerza una consulta nueva.
"""
import argparse
import hashlib
import json
import sys

import openai

from m2_rag.ingest.chunking import STRATEGIES
from m2_rag.src import cache, vector_store
from m2_rag.src.embeddings import get_embedding_model
from m2_rag.src.generator import MODEL, extract_citations, generate_answer, load_prompt
from m2_rag.src.retriever import MODES, get_top_k, retrieve

MAX_QUESTION_CHARS = 1000
DEFAULT_STRATEGY = "headers"  # la elegida con el golden dataset (docs/M2)


class InvalidQuestionError(ValueError):
    """La pregunta está vacía o es demasiado larga; no se reintenta."""


def validate_question(question: str) -> str:
    question = question.strip()
    if not question:
        raise InvalidQuestionError("La pregunta está vacía.")
    if len(question) > MAX_QUESTION_CHARS:
        raise InvalidQuestionError(f"La pregunta supera el máximo de {MAX_QUESTION_CHARS} caracteres.")
    return question


def answer_cache_key(question: str, strategy: str, mode: str, top_k: int) -> str:
    """Todo lo que puede cambiar la respuesta: si algo cambia, la clave cambia y la entrada vieja no se usa."""
    modelo = get_embedding_model()
    coleccion = vector_store.open_collection(vector_store.get_client(), strategy, modelo)
    return cache.make_key(
        cache.normalize_question(question), strategy, mode, top_k, MODEL, modelo,
        hashlib.sha256(load_prompt().encode("utf-8")).hexdigest(),  # editar el prompt invalida las respuestas guardadas
        vector_store.index_fingerprint(coleccion),  # reindexar con otro contenido también
    )


def answer_question(
    question: str, strategy: str, top_k: int | None = None, mode: str = "hybrid", use_cache: bool = True
) -> tuple[dict, list[str], bool]:
    """Devuelve (el JSON del contrato, las citas inventadas, si salió de la caché).

    Citas inventadas: ids que el modelo citó pero no recuperamos.
    """
    question = validate_question(question)
    top_k = top_k or get_top_k()

    clave = answer_cache_key(question, strategy, mode, top_k) if use_cache and cache.is_enabled() else None
    if clave and (guardado := cache.get("answers", clave)) is not None:
        guardado["contract"]["user_question"] = question  # la pregunta tal como llegó esta vez
        return guardado["contract"], guardado["invented"], True

    hits = retrieve(question, strategy, top_k, mode, use_cache)
    respuesta = generate_answer(question, hits)
    citados, inventados = extract_citations(respuesta.text, {hit.chunk_id for hit in hits})

    contrato = {
        "user_question": question,
        "system_answer": respuesta.text,
        "chunks_related": [  # todos los chunks recuperados, del más al menos relevante; "cited" marca los que la respuesta cita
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
    if clave:
        cache.put("answers", clave, {"contract": contrato, "invented": inventados})
    return contrato, inventados, False


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Responde una pregunta con la documentación interna de Nubbix.")
    parser.add_argument("question", nargs="+", help="la pregunta, entre comillas")
    parser.add_argument("--strategy", default=DEFAULT_STRATEGY, choices=sorted(STRATEGIES), help="índice a consultar (por defecto, headers)")
    parser.add_argument("--top-k", type=int, help="chunks a recuperar (por defecto, la variable TOP_K)")
    parser.add_argument("--mode", choices=MODES, default="hybrid", help="tipo de búsqueda (por defecto, híbrida)")
    parser.add_argument("--no-cache", action="store_true", help="ignora la caché y consulta de nuevo (no la borra)")
    opciones = parser.parse_args(args)

    try:
        contrato, inventados, desde_cache = answer_question(
            " ".join(opciones.question), opciones.strategy, opciones.top_k, opciones.mode, not opciones.no_cache
        )
    except InvalidQuestionError as error:
        print(f"[error] Pregunta inválida: {error}", file=sys.stderr)
        return 1
    except (ValueError, openai.OpenAIError) as error:
        print(f"[error] {type(error).__name__}: {error}", file=sys.stderr)
        return 2

    if desde_cache:
        print("[cache] Respuesta servida desde la caché: no se llamó a ninguna API.", file=sys.stderr)
    if inventados:
        print(f"[aviso] La respuesta cita identificadores que no se recuperaron: {inventados}", file=sys.stderr)
    print(json.dumps(contrato, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
