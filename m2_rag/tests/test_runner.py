import pytest

from m2_rag.evals import correctness, groundedness, runner


def test_average_promedia_cada_metrica():
    filas = [{"precision": 0.2, "recall": 1.0, "hit": 1.0, "mrr": 1.0}, {"precision": 0.4, "recall": 0.0, "hit": 0.0, "mrr": 0.0}]
    medias = runner.average(filas)
    assert medias == pytest.approx({"precision": 0.3, "recall": 0.5, "hit": 0.5, "mrr": 0.5})


def test_correctness_sin_generation_es_un_error_de_uso():
    with pytest.raises(SystemExit):
        runner.main(["--correctness"])


@pytest.fixture
def sin_retrieval(monkeypatch):
    """Anula la parte de retrieval (usa índice y API): estos tests solo miran cómo se encadena la generación."""
    monkeypatch.setattr(runner, "get_top_k", lambda: 5)
    monkeypatch.setattr(runner, "load_dataset", lambda: [])
    monkeypatch.setattr(runner, "embed_texts", lambda textos: type("R", (), {"vectors": [], "model": "m", "total_tokens": 0})())
    monkeypatch.setattr(runner, "evaluate", lambda *a, **k: [])
    monkeypatch.setattr(runner, "print_table", lambda *a, **k: None)


def test_generation_corre_groundedness_con_hybrid_por_defecto(monkeypatch, sin_retrieval):
    recibido = []
    monkeypatch.setattr(groundedness, "main", lambda args: recibido.append(args) or 0)
    assert runner.main(["--strategies", "headers", "--modes", "lexical", "--generation"]) == 0
    assert recibido[0][:4] == ["--strategies", "headers", "--modes", "lexical"]  # respeta --modes si se pasa


def test_generation_sin_modes_usa_hybrid_y_correctness_juzga_la_corrida_recien_guardada(monkeypatch, sin_retrieval):
    llamadas = []
    monkeypatch.setattr(groundedness, "main", lambda args: llamadas.append(("groundedness", args)) or 0)
    monkeypatch.setattr(correctness, "main", lambda args: llamadas.append(("correctness", args)) or 0)
    runner.main(["--modes", "lexical", "--generation", "--correctness"])
    assert [nombre for nombre, _ in llamadas] == ["groundedness", "correctness"]


def test_si_falla_groundedness_no_se_corre_correctness(monkeypatch, sin_retrieval):
    llamadas = []
    monkeypatch.setattr(groundedness, "main", lambda args: 1)
    monkeypatch.setattr(correctness, "main", lambda args: llamadas.append(args) or 0)
    assert runner.main(["--modes", "lexical", "--generation", "--correctness"]) == 1
    assert llamadas == []
