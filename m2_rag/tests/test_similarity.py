import pytest

from m2_rag.src.similarity import cosine_similarity


def test_misma_direccion_da_uno_aunque_cambie_el_largo():
    assert cosine_similarity([1, 2, 3], [2, 4, 6]) == pytest.approx(1.0)


def test_perpendiculares_dan_cero_y_opuestos_menos_uno():
    assert cosine_similarity([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine_similarity([1, 0], [-1, 0]) == pytest.approx(-1.0)


def test_ejemplo_a_mano():
    # (1*2 + 0*1) / (1 * sqrt(5)) = 2 / 2.236...
    assert cosine_similarity([1, 0], [2, 1]) == pytest.approx(2 / 5**0.5)


def test_distinta_cantidad_de_dimensiones_es_un_error_que_sugiere_modelos_distintos():
    with pytest.raises(ValueError, match="modelos de embeddings distintos"):
        cosine_similarity([1, 2], [1, 2, 3])


def test_vector_nulo_es_un_error():
    with pytest.raises(ValueError, match="nulo"):
        cosine_similarity([0, 0], [1, 1])
