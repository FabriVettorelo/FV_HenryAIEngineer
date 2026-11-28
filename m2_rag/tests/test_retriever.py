import pytest

from m2_rag.src import retriever
from m2_rag.src.lexical import LexicalIndex
from m2_rag.src.retriever import get_top_k, rrf_fuse, search_with
from m2_rag.src.vector_store import SearchHit


def hit(chunk_id: str, score: float = 0.0) -> SearchHit:
    return SearchHit(chunk_id, "doc.md", "", "headers", f"texto {chunk_id}", score)


def ids(hits):
    return [h.chunk_id for h in hits]


# --- RRF ---------------------------------------------------------------------------------------------------------

def test_rrf_ejemplo_a_mano():
    vectorial = [hit("A"), hit("B"), hit("C"), hit("D")]
    lexica = [hit("C"), hit("A"), hit("E")]
    fusion = rrf_fuse([vectorial, lexica])
    assert ids(fusion) == ["A", "C", "B", "E", "D"]
    puntajes = {h.chunk_id: h.score for h in fusion}
    assert puntajes["A"] == pytest.approx(1 / 61 + 1 / 62)
    assert puntajes["C"] == pytest.approx(1 / 63 + 1 / 61)
    assert puntajes["B"] == pytest.approx(1 / 62)  # solo aparece en una lista


def test_rrf_el_acuerdo_entre_buscadores_le_gana_a_un_primer_puesto_solitario():
    fusion = rrf_fuse([[hit("X"), hit("Y"), hit("Z")], [hit("W"), hit("Y")]])
    assert fusion[0].chunk_id == "Y"  # 2.º en ambas supera al 1.º de una sola lista


def test_rrf_ignora_los_puntajes_originales():
    a = rrf_fuse([[hit("A", 0.99), hit("B", 0.01)]])
    b = rrf_fuse([[hit("A", 5.0), hit("B", 4.9)]])
    assert [h.score for h in a] == [h.score for h in b]


def test_rrf_empate_gana_el_que_aparece_antes_en_la_primera_lista():
    fusion = rrf_fuse([[hit("A"), hit("B")], [hit("B"), hit("A")]])  # mismos totales
    assert ids(fusion) == ["A", "B"]


def test_rrf_con_una_lista_vacia_equivale_a_usar_solo_la_otra():
    assert ids(rrf_fuse([[hit("A"), hit("B")], []])) == ["A", "B"]
    assert rrf_fuse([[], []]) == []


def test_rrf_no_duplica_chunks_ni_modifica_los_originales():
    original = hit("A", 0.8)
    fusion = rrf_fuse([[original], [original]])
    assert len(fusion) == 1 and original.score == 0.8


def test_rrf_k_mas_alto_achata_la_diferencia_entre_puestos():
    uno_dos = lambda k: (lambda f: f[0].score - f[1].score)(rrf_fuse([[hit("A"), hit("B")]], k=k))
    assert uno_dos(1) > uno_dos(60)


# --- modos de búsqueda -------------------------------------------------------------------------------------------

@pytest.fixture
def buscadores(monkeypatch):
    vectoriales = [hit("v1"), hit("comun"), hit("v3")]
    monkeypatch.setattr(retriever.vector_store, "search", lambda coleccion, vector, k: vectoriales[:k])

    class LexicoFalso(LexicalIndex):
        def __init__(self):
            pass

        def search(self, question, top_k):
            return [hit("comun"), hit("l2")][:top_k]

    return LexicoFalso()


def test_modo_vector_usa_solo_la_busqueda_vectorial(buscadores):
    assert ids(search_with("q", [0.1], None, buscadores, 2, "vector")) == ["v1", "comun"]


def test_modo_lexical_no_necesita_vector(buscadores):
    assert ids(search_with("q", None, None, buscadores, 2, "lexical")) == ["comun", "l2"]


def test_modo_hybrid_fusiona_y_recorta_a_top_k(buscadores):
    resultado = search_with("q", [0.1], None, buscadores, 2, "hybrid")
    assert ids(resultado)[0] == "comun" and len(resultado) == 2  # el chunk que ambos encuentran queda primero


def test_vector_o_hybrid_sin_vector_es_un_error(buscadores):
    for modo in ("vector", "hybrid"):
        with pytest.raises(ValueError, match="necesita el vector"):
            search_with("q", None, None, buscadores, 2, modo)


def test_modo_desconocido_es_un_error(buscadores):
    with pytest.raises(ValueError, match="Modo de búsqueda desconocido"):
        search_with("q", [0.1], None, buscadores, 2, "magico")


# --- TOP_K -------------------------------------------------------------------------------------------------------

def test_get_top_k_por_defecto_y_desde_la_variable(monkeypatch):
    monkeypatch.delenv("TOP_K", raising=False)
    assert get_top_k() == 5
    monkeypatch.setenv("TOP_K", " 3 ")
    assert get_top_k() == 3


@pytest.mark.parametrize("valor", ["0", "-2", "abc"])
def test_get_top_k_invalido_es_un_error(monkeypatch, valor):
    monkeypatch.setenv("TOP_K", valor)
    with pytest.raises(ValueError):
        get_top_k()
