"""La ingesta completa con embeddings simulados y un Chroma temporal: ninguna llamada a la API."""
import pytest

from m2_rag.ingest import ingest as modulo
from m2_rag.src import vector_store
from m2_rag.src.embeddings import EmbeddingResult

MODELO = "modelo-de-prueba"


def embeddings_falsos(textos, modelo):
    vectores = [[float(i % 3 + 1), 1.0, 0.5] for i, _ in enumerate(textos)]
    return EmbeddingResult(model=modelo, vectors=vectores, total_tokens=len(textos) * 10)


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(modulo, "embed_texts", embeddings_falsos)
    return vector_store.get_client(tmp_path / "chroma")


@pytest.mark.parametrize("estrategia, cantidad", [("headers", 18), ("fixed", 27)])
def test_ingesta_indexa_todos_los_chunks_de_la_estrategia(cliente, estrategia, cantidad):
    resumen = modulo.ingest(estrategia, client=cliente, model=MODELO)
    assert resumen["chunks"] == cantidad and resumen["dimensions"] == 3 and resumen["tokens"] == cantidad * 10
    assert resumen["cost_usd"] is None  # el modelo de prueba no tiene precio documentado
    assert vector_store.open_collection(cliente, estrategia, MODELO).count() == cantidad


def test_reingestar_reemplaza_el_indice_en_vez_de_duplicarlo(cliente):
    modulo.ingest("headers", client=cliente, model=MODELO)
    modulo.ingest("headers", client=cliente, model=MODELO)
    assert vector_store.open_collection(cliente, "headers", MODELO).count() == 18


def test_si_falla_la_api_el_indice_anterior_queda_intacto(cliente, monkeypatch):
    modulo.ingest("headers", client=cliente, model=MODELO)

    def api_caida(textos, modelo):
        raise ValueError("API caída")

    monkeypatch.setattr(modulo, "embed_texts", api_caida)
    with pytest.raises(ValueError, match="API caída"):
        modulo.ingest("headers", client=cliente, model=MODELO)
    assert vector_store.open_collection(cliente, "headers", MODELO).count() == 18  # no se borró nada


def test_main_informa_el_error_y_devuelve_2(monkeypatch, capsys):
    def falla(estrategia):
        raise ValueError("sin corpus")

    monkeypatch.setattr(modulo, "ingest", falla)
    assert modulo.main(["--strategy", "headers"]) == 2
    assert "[error] ValueError: sin corpus" in capsys.readouterr().err


def test_main_exige_una_estrategia_valida():
    with pytest.raises(SystemExit):
        modulo.main(["--strategy", "inexistente"])
