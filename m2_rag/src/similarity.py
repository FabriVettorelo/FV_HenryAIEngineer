import math


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Coseno del ángulo entre dos vectores: 1 = misma dirección, 0 = sin relación, -1 = opuestos.

    Compara la *dirección* y no el largo: [1, 2, 3] y [2, 4, 6] dan 1.0.
    """
    if len(a) != len(b):
        raise ValueError(
            f"Los vectores tienen distinta cantidad de dimensiones ({len(a)} y {len(b)}): "
            "¿vienen de modelos de embeddings distintos?"
        )
    producto = sum(x * y for x, y in zip(a, b))
    norma_a = math.sqrt(sum(x * x for x in a))
    norma_b = math.sqrt(sum(y * y for y in b))
    if norma_a == 0 or norma_b == 0:
        raise ValueError("No se puede comparar con un vector nulo.")
    return producto / (norma_a * norma_b)
