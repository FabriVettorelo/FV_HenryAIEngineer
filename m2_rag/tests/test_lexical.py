import pytest

from m2_rag.src.lexical import STOPWORDS, LexicalIndex, normalize, tokenize
from m2_rag.src.vector_store import SearchHit


def hit(chunk_id: str, text: str) -> SearchHit:
    return SearchHit(chunk_id, "doc.md", "", "headers", text, 0.0)


# BM25 da puntaje 0 a un término que está en la mitad de los documentos: el corpus de prueba necesita varios chunks.
CHUNKS = [
    hit("a", "Las rendiciones se cargan en ExpenseHub antes del día 25"),
    hit("b", "Las vacaciones son de 14 días corridos"),
    hit("c", "El sueldo se paga el último día hábil del mes"),
    hit("d", "Las contraseñas de Google Workspace expiran cada 90 días"),
    hit("e", "Los backups se ejecutan cada 6 horas"),
]


def test_normalize_pasa_a_minusculas_y_quita_tildes():
    assert normalize("Rendición Fiscal ÁÉÍÓÚ ñ") == "rendicion fiscal aeiou n"  # la ñ es 'n' + tilde suelta: pierde la tilde


def test_tokenize_separa_palabras_y_conserva_numeros_y_canales():
    assert tokenize("#it-ops USD 500", use_stopwords=False) == ["it", "ops", "usd", "500"]


def test_tokenize_descarta_palabras_vacias_pero_conserva_las_que_cambian_el_sentido():
    assert tokenize("¿Cuánto es el sueldo de la empresa?") == ["sueldo", "empresa"]
    for palabra in ("no", "sin", "antes", "despues", "hasta", "desde", "nunca", "mas", "menos", "entre"):
        assert palabra not in STOPWORDS
        assert tokenize(palabra) == [palabra]


def test_tokenize_sin_stopwords_las_deja_todas():
    assert tokenize("el sueldo de la empresa", use_stopwords=False) == ["el", "sueldo", "de", "la", "empresa"]


def test_indice_vacio_es_un_error():
    with pytest.raises(ValueError):
        LexicalIndex([])


def test_encuentra_el_chunk_con_el_termino_exacto():
    resultados = LexicalIndex(CHUNKS).search("ExpenseHub", top_k=3)
    assert [h.chunk_id for h in resultados] == ["a"] and resultados[0].score > 0


def test_ignora_tildes_y_mayusculas_de_la_pregunta():
    assert LexicalIndex(CHUNKS).search("CONTRASEÑAS", 3)[0].chunk_id == "d"
    assert LexicalIndex(CHUNKS).search("contrasenas", 3)[0].chunk_id == "d"


def test_sin_palabras_en_comun_devuelve_lista_vacia():
    assert LexicalIndex(CHUNKS).search("gimnasio mascotas", top_k=3) == []


def test_pregunta_solo_de_palabras_vacias_devuelve_lista_vacia():
    assert LexicalIndex(CHUNKS).search("¿Qué es el de la?", top_k=3) == []


def test_respeta_top_k_y_ordena_de_mayor_a_menor_puntaje():
    resultados = LexicalIndex(CHUNKS).search("dias cada", top_k=2)
    assert len(resultados) == 2
    assert resultados[0].score >= resultados[1].score


def test_no_hace_stemming_rendicion_no_encuentra_rendiciones():
    """Limitación documentada: son palabras distintas para BM25 (se resolvería con una raíz común)."""
    assert LexicalIndex(CHUNKS).search("rendicion", top_k=3) == []


def test_search_no_modifica_los_chunks_del_indice():
    indice = LexicalIndex(CHUNKS)
    indice.search("ExpenseHub", 3)
    assert all(h.score == 0.0 for h in indice.chunks)


def test_from_collection_arma_el_indice_con_ids_textos_y_metadatos():
    class ColeccionFalsa:
        def get(self, include):
            assert set(include) == {"documents", "metadatas"}
            return {
                "ids": [c.chunk_id for c in CHUNKS],
                "documents": [c.text for c in CHUNKS],
                "metadatas": [{"source": "doc.md", "section": "S", "strategy": "headers"}] * len(CHUNKS),
            }

    indice = LexicalIndex.from_collection(ColeccionFalsa())
    assert [h.chunk_id for h in indice.search("ExpenseHub", 3)] == ["a"]
    assert indice.chunks[0].section == "S"
