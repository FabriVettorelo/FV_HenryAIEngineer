import json
from types import SimpleNamespace

import pytest

from m2_rag.src import query
from m2_rag.src.vector_store import SearchHit

HITS = [
    SearchHit("hr_policies.md_0", "hr_policies.md", "Licencias", "headers", "14 días corridos.", 0.912345),
    SearchHit("finance_processes.md_0", "finance_processes.md", "Reintegro", "headers", "Antes del día 25.", 0.5),
]


def test_validate_question_recorta_y_rechaza_vacias_o_demasiado_largas():
    assert query.validate_question("  ¿Hola?  ") == "¿Hola?"
    with pytest.raises(query.InvalidQuestionError):
        query.validate_question("   ")
    with pytest.raises(query.InvalidQuestionError):
        query.validate_question("a" * (query.MAX_QUESTION_CHARS + 1))


@pytest.fixture
def servicio(monkeypatch):
    monkeypatch.setattr(query, "retrieve", lambda question, strategy, top_k, mode, use_cache: HITS)
    monkeypatch.setattr(
        query, "generate_answer",
        lambda question, hits: SimpleNamespace(text="Son 14 días [hr_policies.md_0]. Y algo [it_manual.md_9]."),
    )


def test_el_contrato_tiene_las_tres_claves_y_marca_los_chunks_citados(servicio):
    contrato, inventados, de_cache = query.answer_question("¿Cuántos días?", "headers", top_k=2, use_cache=False)
    assert list(contrato) == ["user_question", "system_answer", "chunks_related"]
    assert contrato["user_question"] == "¿Cuántos días?" and not de_cache
    primero, segundo = contrato["chunks_related"]
    assert primero == {
        "chunk_id": "hr_policies.md_0", "source": "hr_policies.md", "section": "Licencias",
        "content": "14 días corridos.", "score": 0.9123, "cited": True,
    }
    assert segundo["cited"] is False  # se recuperó pero la respuesta no lo cita
    assert inventados == ["it_manual.md_9"]  # citó un id que no se recuperó


def test_main_imprime_solo_json_por_stdout_y_los_avisos_por_stderr(servicio, capsys):
    assert query.main(["¿Cuántos días?", "--no-cache"]) == 0
    salida = capsys.readouterr()
    assert json.loads(salida.out)["system_answer"].startswith("Son 14")
    assert "it_manual.md_9" in salida.err  # aviso de cita inventada


def test_pregunta_invalida_termina_con_codigo_1(capsys):
    assert query.main(["   "]) == 1
    assert "Pregunta inválida" in capsys.readouterr().err


def test_falla_del_servicio_termina_con_codigo_2(monkeypatch, capsys):
    def sin_indice(*args, **kwargs):
        raise ValueError("No existe el índice")

    monkeypatch.setattr(query, "answer_question", sin_indice)
    assert query.main(["¿Cuántos días?"]) == 2
    assert "No existe el índice" in capsys.readouterr().err


def test_por_defecto_usa_headers_y_busqueda_hibrida(monkeypatch):
    recibido = {}

    def falso(question, strategy, top_k, mode, use_cache):
        recibido.update(strategy=strategy, mode=mode, use_cache=use_cache)
        raise ValueError("corte")

    monkeypatch.setattr(query, "answer_question", falso)
    query.main(["¿Cuántos días?"])
    assert recibido == {"strategy": "headers", "mode": "hybrid", "use_cache": True}
