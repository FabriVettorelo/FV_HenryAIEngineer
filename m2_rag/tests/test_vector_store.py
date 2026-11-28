"""Chroma real pero en una carpeta temporal: no usa ninguna API ni toca el índice del proyecto."""
import pytest

from m2_rag.ingest.chunking import Chunk
from m2_rag.src import vector_store
from m2_rag.src.similarity import cosine_similarity

MODELO = "modelo-de-prueba"


def chunk(numero: int, texto: str) -> Chunk:
    return Chunk(f"doc.md_{numero}", "doc.md", f"Sección {numero}", "headers", texto)


CHUNKS = [chunk(0, "vacaciones"), chunk(1, "sueldo"), chunk(2, "mezcla")]
VECTORES = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [1.0, 1.0, 0.0]]


@pytest.fixture
def cliente(tmp_path):
    return vector_store.get_client(tmp_path / "chroma")


@pytest.fixture
def coleccion(cliente):
    col = vector_store.rebuild_collection(cliente, "headers", MODELO)
    vector_store.add_chunks(col, CHUNKS, VECTORES)
    return col


def test_search_ordena_por_similitud_y_el_score_es_el_coseno(coleccion):
    consulta = [1.0, 0.1, 0.0]
    hits = vector_store.search(coleccion, consulta, top_k=3)
    assert [h.chunk_id for h in hits] == ["doc.md_0", "doc.md_2", "doc.md_1"]
    for h, vector in zip(hits, [VECTORES[0], VECTORES[2], VECTORES[1]]):
        assert h.score == pytest.approx(cosine_similarity(consulta, vector), abs=1e-4)
    assert hits[0].section == "Sección 0" and hits[0].text == "vacaciones" and hits[0].strategy == "headers"


def test_search_pide_como_maximo_lo_que_hay(coleccion):
    assert len(vector_store.search(coleccion, [1.0, 0.0, 0.0], top_k=50)) == 3


def test_search_en_coleccion_vacia_devuelve_lista_vacia(cliente):
    vacia = vector_store.rebuild_collection(cliente, "headers", MODELO)
    assert vector_store.search(vacia, [1.0, 0.0, 0.0], top_k=3) == []


def test_add_chunks_exige_un_vector_por_chunk(cliente):
    col = vector_store.rebuild_collection(cliente, "headers", MODELO)
    with pytest.raises(ValueError, match="3 chunks pero 2 vectores"):
        vector_store.add_chunks(col, CHUNKS, VECTORES[:2])


def test_open_collection_de_una_estrategia_sin_indexar_indica_el_comando(cliente):
    with pytest.raises(ValueError, match="m2_rag.ingest.ingest --strategy fixed"):
        vector_store.open_collection(cliente, "fixed", MODELO)


def test_open_collection_rechaza_un_modelo_distinto_al_de_la_ingesta(cliente, coleccion):
    with pytest.raises(ValueError, match="no son comparables"):
        vector_store.open_collection(cliente, "headers", "otro-modelo")
    assert vector_store.open_collection(cliente, "headers", MODELO).count() == 3


def test_rebuild_borra_lo_anterior(cliente, coleccion):
    nueva = vector_store.rebuild_collection(cliente, "headers", MODELO)
    assert nueva.count() == 0


def test_una_coleccion_por_estrategia(cliente, coleccion):
    otra = vector_store.rebuild_collection(cliente, "fixed", MODELO)
    assert otra.count() == 0 and coleccion.count() == 3
    assert vector_store.collection_name("fixed") == "nubbix_fixed"


def test_huella_estable_y_sensible_al_contenido(cliente, coleccion):
    huella = vector_store.index_fingerprint(coleccion)
    reindexada = vector_store.rebuild_collection(cliente, "headers", MODELO)
    vector_store.add_chunks(reindexada, CHUNKS, VECTORES)
    assert vector_store.index_fingerprint(reindexada) == huella  # mismo contenido: la caché sigue valiendo

    cambiada = vector_store.rebuild_collection(cliente, "headers", MODELO)
    vector_store.add_chunks(cambiada, [chunk(0, "vacaciones de 15 días")] + CHUNKS[1:], VECTORES)
    assert vector_store.index_fingerprint(cambiada) != huella  # otro texto: se invalidan las respuestas guardadas


def test_persist_path_relativo_se_toma_desde_la_raiz_del_proyecto(monkeypatch, tmp_path):
    monkeypatch.setenv("CHROMA_PERSIST_DIR", "algo/indice")
    assert vector_store.persist_path() == vector_store.PROJECT_ROOT / "algo" / "indice"
    monkeypatch.setenv("CHROMA_PERSIST_DIR", str(tmp_path))
    assert vector_store.persist_path() == tmp_path
