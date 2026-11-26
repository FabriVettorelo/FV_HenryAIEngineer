from dataclasses import dataclass


@dataclass
class LLMResponse:
    """Respuesta de un proveedor, sin importar cuál sea: texto y tokens consumidos."""

    text: str
    prompt_tokens: int
    completion_tokens: int
