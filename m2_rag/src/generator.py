"""Generador: arma el contexto con los chunks recuperados, llama al LLM y extrae las citas de la respuesta."""
import re
import time
from pathlib import Path

import yaml

from common.clients.openai_client import create_openai_client
from common.metrics import log_request
from common.schemas import LLMResponse
from m2_rag.src.vector_store import SearchHit

MODEL = "gpt-4o-mini"
TEMPERATURE = 0  # responder con lo que dicen los documentos pide respuestas estables, no creativas
MAX_TOKENS = 500
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
PROMPT_FILES = {"v1": "generation.yaml", "v2": "generation_v2.yaml"}  # versiones comparables con el runner
DEFAULT_PROMPT_VERSION = "v2"  # elegido por mediciones: menos rechazos indebidos que v1, sin perder rechazos correctos (docs/M2)
PROMPT_PATH = PROMPTS_DIR / PROMPT_FILES[DEFAULT_PROMPT_VERSION]

REFUSAL_MESSAGE = "No encontré esa información en la documentación oficial de Nubbix."  # el prompt pide esta frase exacta

CITATION_PATTERN = re.compile(r"\[([\w.\-]+_\d+)\]")  # por ejemplo [hr_policies.md_1]
CONTEXT_TAGS = re.compile(r"</?(?:pregunta|fragmentos)>", re.IGNORECASE)


def load_prompt(path: Path = PROMPT_PATH) -> str:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["system"]


def load_prompt_version(version: str) -> str:
    if version not in PROMPT_FILES:
        raise ValueError(f"Versión de prompt desconocida: {version!r}. Opciones: {', '.join(PROMPT_FILES)}.")
    return load_prompt(PROMPTS_DIR / PROMPT_FILES[version])


def build_user_message(question: str, hits: list[SearchHit]) -> str:
    """Los fragmentos y la pregunta van en bloques separados; si la pregunta trae las etiquetas, se eliminan."""
    fragmentos = "\n\n".join(f"[{hit.chunk_id}]\n{hit.text}" for hit in hits)
    pregunta = CONTEXT_TAGS.sub("", question).strip()
    return f"<fragmentos>\n{fragmentos}\n</fragmentos>\n\n<pregunta>\n{pregunta}\n</pregunta>"


def generate_answer(question: str, hits: list[SearchHit], system_prompt: str | None = None) -> LLMResponse:
    """Una llamada al LLM con la pregunta y los chunks recuperados; registra la llamada en data/metrics.jsonl."""
    client = create_openai_client()
    inicio = time.perf_counter()
    response = client.chat.completions.create(
        model=MODEL,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
        messages=[
            {"role": "system", "content": system_prompt or load_prompt()},
            {"role": "user", "content": build_user_message(question, hits)},
        ],
    )
    resultado = LLMResponse(
        text=(response.choices[0].message.content or "").strip(),
        prompt_tokens=response.usage.prompt_tokens,
        completion_tokens=response.usage.completion_tokens,
    )
    log_request("openai", MODEL, resultado, time.perf_counter() - inicio)
    return resultado


def extract_citations(answer: str, valid_ids: set[str]) -> tuple[list[str], list[str]]:
    """Identificadores citados en la respuesta, sin repetir: (los que existen entre los recuperados, los inventados)."""
    citados = list(dict.fromkeys(CITATION_PATTERN.findall(answer)))
    return [i for i in citados if i in valid_ids], [i for i in citados if i not in valid_ids]
