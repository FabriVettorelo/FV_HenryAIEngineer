import pytest

from m2_rag.evals.retrieval_metrics import hit_at_k, precision_at_k, recall_at_k, reciprocal_rank, score_question

RECUPERADOS = ["a", "b", "c", "d", "e"]


def test_precision_divide_por_k_aunque_haya_menos_resultados():
    assert precision_at_k(["a"], ["a"], k=5) == pytest.approx(0.2)


def test_precision_y_recall_con_un_acierto_de_dos_esperados():
    assert precision_at_k(RECUPERADOS, ["b", "z"], k=5) == pytest.approx(0.2)
    assert recall_at_k(RECUPERADOS, ["b", "z"], k=5) == pytest.approx(0.5)


def test_solo_cuentan_los_primeros_k():
    assert recall_at_k(RECUPERADOS, ["e"], k=3) == 0.0
    assert hit_at_k(RECUPERADOS, ["e"], k=3) == 0.0
    assert hit_at_k(RECUPERADOS, ["e"], k=5) == 1.0


def test_mrr_es_la_inversa_del_puesto_del_primer_acierto():
    assert reciprocal_rank(RECUPERADOS, ["a"], k=5) == 1.0
    assert reciprocal_rank(RECUPERADOS, ["c", "e"], k=5) == pytest.approx(1 / 3)
    assert reciprocal_rank(RECUPERADOS, ["z"], k=5) == 0.0


def test_recall_sin_esperados_es_un_error():
    with pytest.raises(ValueError):
        recall_at_k(RECUPERADOS, [], k=5)


def test_score_question_junta_las_cuatro_metricas():
    assert score_question(RECUPERADOS, ["b"], k=5) == {"precision": pytest.approx(0.2), "recall": 1.0, "hit": 1.0, "mrr": 0.5}
