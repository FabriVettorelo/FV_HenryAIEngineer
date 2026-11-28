"""Llamada común a un LLM juez: pide un JSON, lo valida con Pydantic y registra la llamada en data/metrics.jsonl.

La usan las evaluaciones de groundedness y de corrección. Limitación conocida: el juez es de la misma familia que el
modelo que genera las respuestas (gpt-4o-mini), así que puede ser indulgente con errores propios.
"""
import time
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from common.clients.openai_client import create_openai_client
from common.metrics import log_request
from common.schemas import LLMResponse

T = TypeVar("T", bound=BaseModel)

JUDGE_MODEL = "gpt-4o-mini"
JUDGE_TEMPERATURE = 0
JUDGE_MAX_TOKENS = 800
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt(name: str) -> str:
    with open(PROMPTS_DIR / name, encoding="utf-8") as f:
        return yaml.safe_load(f)["system"]


def ask_judge(system_prompt: str, user_message: str, schema: type[T], attempts: int = 2) -> tuple[T, int]:
    """Una llamada al juez con salida JSON validada (un reintento si viene mal formada). Devuelve (veredicto, tokens)."""
    client = create_openai_client()
    tokens = 0
    for intento in range(1, attempts + 1):
        inicio = time.perf_counter()
        response = client.chat.completions.create(
            model=JUDGE_MODEL,
            temperature=JUDGE_TEMPERATURE,
            max_tokens=JUDGE_MAX_TOKENS,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}],
        )
        resultado = LLMResponse(
            text=(response.choices[0].message.content or "").strip(),
            prompt_tokens=response.usage.prompt_tokens,
            completion_tokens=response.usage.completion_tokens,
        )
        log_request("openai", JUDGE_MODEL, resultado, time.perf_counter() - inicio)
        tokens += resultado.prompt_tokens + resultado.completion_tokens
        try:
            return schema.model_validate_json(resultado.text), tokens
        except ValidationError:
            if intento == attempts:
                raise ValueError(f"El juez devolvió un JSON inválido {attempts} veces: {resultado.text[:200]!r}") from None
    raise AssertionError("inalcanzable")
