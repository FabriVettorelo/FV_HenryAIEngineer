"""Integridad del golden dataset: si cambia el corpus o el chunking, estos tests avisan que hay que reetiquetar."""
import copy
from collections import Counter

import pytest

from m2_rag.evals.label_dataset import label
from m2_rag.evals.runner import load_dataset
from m2_rag.ingest.chunking import CORPUS_DIR, STRATEGIES
from m2_rag.src.generator import REFUSAL_MESSAGE

TIPOS = {"direct", "synonym", "cross_doc", "distractor", "out_of_scope", "edge", "adversarial"}
OBLIGATORIOS = {"direct", "synonym", "cross_doc", "distractor", "out_of_scope"}  # los 5 tipos que pide la consigna


@pytest.fixture(scope="module")
def dataset():
    return load_dataset()


def test_tiene_al_menos_25_preguntas_con_ids_unicos(dataset):
    assert len(dataset) >= 25
    assert len({q["id"] for q in dataset}) == len(dataset)


def test_cubre_los_tipos_obligatorios_y_no_usa_tipos_desconocidos(dataset):
    tipos = Counter(q["type"] for q in dataset)
    assert set(tipos) <= TIPOS and OBLIGATORIOS <= set(tipos)


def test_cada_pregunta_tiene_los_campos_esperados(dataset):
    for q in dataset:
        assert {"id", "type", "answerable", "question", "expected_answer", "evidence", "expected_chunks"} <= set(q), q["id"]
        assert set(q["expected_chunks"]) == set(STRATEGIES), q["id"]
        assert q["question"].strip() and q["expected_answer"].strip()


def test_las_preguntas_sin_respuesta_esperan_el_rechazo_y_ningun_chunk(dataset):
    for q in (q for q in dataset if not q["answerable"]):
        assert q["expected_answer"].startswith(REFUSAL_MESSAGE), q["id"]
        assert q["evidence"] == [] and all(v == [] for v in q["expected_chunks"].values()), q["id"]


def test_las_preguntas_respondibles_tienen_evidencia_y_chunks_para_cada_estrategia(dataset):
    for q in (q for q in dataset if q["answerable"]):
        assert q["evidence"], q["id"]
        for estrategia, esperados in q["expected_chunks"].items():
            assert esperados, f"{q['id']} sin chunks esperados en {estrategia}"


def test_cada_frase_de_evidencia_existe_literalmente_en_el_corpus(dataset):
    corpus = {p.name: p.read_text(encoding="utf-8") for p in CORPUS_DIR.glob("*.md")}
    for q in dataset:
        for e in q["evidence"]:
            assert e["snippet"] in corpus[e["source"]], f"{q['id']}: {e['snippet'][:50]!r}"


def test_los_chunks_esperados_guardados_coinciden_con_el_chunking_actual(dataset):
    """Si falla: cambió el corpus o los parámetros del chunking; ejecutar python -m m2_rag.evals.label_dataset."""
    recalculado, _ = label(copy.deepcopy(dataset))
    for guardado, nuevo in zip(dataset, recalculado):
        assert guardado["expected_chunks"] == nuevo["expected_chunks"], guardado["id"]
