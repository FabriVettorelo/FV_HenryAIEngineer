"""Métricas de retrieval para UNA pregunta: comparan los chunks recuperados con los esperados.

`retrieved` es la lista de ids en orden de relevancia (ya recortada a k); `expected` son los ids correctos.
"""


def precision_at_k(retrieved: list[str], expected: list[str], k: int) -> float:
    """De los k lugares disponibles, cuántos ocupa un chunk correcto. Si se recuperan menos de k, igual se divide por k."""
    return len(set(retrieved[:k]) & set(expected)) / k


def recall_at_k(retrieved: list[str], expected: list[str], k: int) -> float:
    """Qué fracción de los chunks esperados aparece entre los primeros k."""
    if not expected:
        raise ValueError("recall no está definido sin chunks esperados.")
    return len(set(retrieved[:k]) & set(expected)) / len(expected)


def hit_at_k(retrieved: list[str], expected: list[str], k: int) -> float:
    """1 si al menos un chunk correcto está entre los primeros k, 0 si no."""
    return 1.0 if set(retrieved[:k]) & set(expected) else 0.0


def reciprocal_rank(retrieved: list[str], expected: list[str], k: int) -> float:
    """1 / puesto del primer chunk correcto (1.º = 1, 2.º = 0,5, 3.º = 0,33...); 0 si no aparece entre los primeros k."""
    for puesto, chunk_id in enumerate(retrieved[:k], start=1):
        if chunk_id in expected:
            return 1 / puesto
    return 0.0


def score_question(retrieved: list[str], expected: list[str], k: int) -> dict[str, float]:
    return {
        "precision": precision_at_k(retrieved, expected, k),
        "recall": recall_at_k(retrieved, expected, k),
        "hit": hit_at_k(retrieved, expected, k),
        "mrr": reciprocal_rank(retrieved, expected, k),
    }
