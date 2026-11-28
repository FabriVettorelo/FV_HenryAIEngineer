"""La caché dentro del flujo: el segundo pedido igual no llama a ninguna API; cambiar algo invalida la entrada."""
import json
from types import SimpleNamespace

import pytest

from common import metrics
from m2_rag.src import embeddings, query, retriever
from m2_rag.src.vector_store import SearchHit

HIT = SearchHit("hr_policies.md_0", "hr_policies.md", "Licencias", "headers", "14 días corridos.", 0.9)


@pytest.fixture
def servicio(monkeypatch):
    """Simula búsqueda, generación e índice, y cuenta cuántas veces se llamó a cada una."""
    llamadas = {"retrieve": 0, "generate": 0, "huella": "indice-v1", "prompt": "prompt-v1"}

    def retrieve(question, strategy, top_k, mode, use_cache):
        llamadas["retrieve"] += 1
        return [HIT]

    def generate(question, hits):
        llamadas["generate"] += 1
        return SimpleNamespace(text="Son 14 días [hr_policies.md_0].")

    monkeypatch.setattr(query, "retrieve", retrieve)
    monkeypatch.setattr(query, "generate_answer", generate)
    monkeypatch.setattr(query, "load_prompt", lambda: llamadas["prompt"])
    monkeypatch.setattr(query, "get_embedding_model", lambda: "modelo-x")
    monkeypatch.setattr(query.vector_store, "get_client", lambda: None)
    monkeypatch.setattr(query.vector_store, "open_collection", lambda *a: None)
    monkeypatch.setattr(query.vector_store, "index_fingerprint", lambda coleccion: llamadas["huella"])
    return llamadas


def test_la_segunda_pregunta_igual_sale_de_la_cache(servicio):
    primero, _, de_cache1 = query.answer_question("¿Cuántos días de vacaciones?", "headers", 5)
    segundo, _, de_cache2 = query.answer_question("¿Cuántos días de vacaciones?", "headers", 5)
    assert (de_cache1, de_cache2) == (False, True)
    assert (servicio["retrieve"], servicio["generate"]) == (1, 1)  # la segunda vez no llamó a nada
    assert segundo == primero


def test_pregunta_con_otras_mayusculas_comparte_entrada_pero_conserva_su_texto(servicio):
    query.answer_question("¿Cuántos días de vacaciones?", "headers", 5)
    contrato, _, de_cache = query.answer_question("  ¿CUÁNTOS días de VACACIONES?  ", "headers", 5)
    assert de_cache and contrato["user_question"] == "¿CUÁNTOS días de VACACIONES?"


@pytest.mark.parametrize("cambio", [
    {"strategy": "fixed"}, {"mode": "vector"}, {"top_k": 3},
])
def test_cambiar_estrategia_modo_o_top_k_no_reutiliza_la_entrada(servicio, cambio):
    query.answer_question("¿Cuántos días?", "headers", 5)
    argumentos = {"strategy": "headers", "top_k": 5, **cambio}
    _, _, de_cache = query.answer_question("¿Cuántos días?", **argumentos)
    assert not de_cache and servicio["generate"] == 2


def test_reindexar_con_otro_contenido_o_cambiar_el_prompt_invalida_la_cache(servicio):
    query.answer_question("¿Cuántos días?", "headers", 5)
    servicio["huella"] = "indice-v2"
    assert not query.answer_question("¿Cuántos días?", "headers", 5)[2]
    servicio["prompt"] = "prompt-v2"
    assert not query.answer_question("¿Cuántos días?", "headers", 5)[2]
    assert servicio["generate"] == 3


def test_sin_cache_siempre_consulta(servicio):
    query.answer_question("¿Cuántos días?", "headers", 5, use_cache=False)
    _, _, de_cache = query.answer_question("¿Cuántos días?", "headers", 5, use_cache=False)
    assert not de_cache and servicio["generate"] == 2


def test_la_caja_de_la_cli_avisa_por_stderr_y_el_stdout_sigue_siendo_json_puro(servicio, capsys):
    query.main(["¿Cuántos días?", "--strategy", "headers"])
    capsys.readouterr()
    assert query.main(["¿Cuántos días?", "--strategy", "headers"]) == 0
    salida = capsys.readouterr()
    assert "[cache]" in salida.err and json.loads(salida.out)["system_answer"].startswith("Son 14")


def test_el_embedding_de_una_pregunta_repetida_no_vuelve_a_pagarse(monkeypatch):
    llamadas = []
    monkeypatch.setattr(retriever, "embed_texts", lambda textos, modelo: llamadas.append(textos) or SimpleNamespace(vectors=[[0.1, 0.2]]))
    assert retriever.embed_query("¿Cuándo cobro?", "m") == [0.1, 0.2]
    assert retriever.embed_query("  ¿cuándo   COBRO?", "m") == [0.1, 0.2]
    assert len(llamadas) == 1
    retriever.embed_query("¿Cuándo cobro?", "otro-modelo")  # otro modelo: otro vector
    assert len(llamadas) == 2


def test_embed_texts_registra_tokens_y_costo_en_metrics(monkeypatch, metricas_temporales):
    class FakeClient:
        class embeddings:
            @staticmethod
            def create(model, input):
                datos = [SimpleNamespace(index=i, embedding=[0.0]) for i, _ in enumerate(input)]
                return SimpleNamespace(data=datos, usage=SimpleNamespace(total_tokens=1_000_000))

    monkeypatch.setattr(embeddings, "create_openai_client", lambda: FakeClient())
    embeddings.embed_texts(["hola"], "text-embedding-3-small")
    registro = json.loads(metricas_temporales.read_text(encoding="utf-8").splitlines()[0])
    assert registro["model"] == "text-embedding-3-small" and registro["total_tokens"] == 1_000_000
    assert registro["cost_usd"] == pytest.approx(0.02)  # 1M de tokens a US$0,02


def test_el_modelo_de_embeddings_tiene_precio_en_la_tabla_comun():
    assert metrics.estimate_cost("text-embedding-3-small", 500_000, 0) == pytest.approx(0.01)
    assert embeddings.estimate_embedding_cost("text-embedding-3-small", 500_000) == pytest.approx(0.01)
