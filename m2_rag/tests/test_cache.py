import json

from m2_rag.src import cache


def test_guardar_y_leer():
    cache.put("answers", "abc", {"x": [1, 2], "texto": "días"})
    assert cache.get("answers", "abc") == {"x": [1, 2], "texto": "días"}


def test_clave_inexistente_devuelve_none():
    assert cache.get("answers", "no-existe") is None


def test_archivo_danado_se_trata_como_ausente():
    cache.put("answers", "abc", {"x": 1})
    (cache.cache_path() / "answers" / "abc.json").write_text("{ a medio escribir", encoding="utf-8")
    assert cache.get("answers", "abc") is None


def test_apagada_ni_lee_ni_escribe(monkeypatch):
    monkeypatch.setenv("CACHE_ENABLED", "false")
    cache.put("answers", "abc", {"x": 1})
    assert not cache.cache_path().exists()
    monkeypatch.setenv("CACHE_ENABLED", "true")
    assert cache.get("answers", "abc") is None  # nunca se guardó


def test_normalize_question_ignora_mayusculas_y_espacios():
    assert cache.normalize_question("  ¿Cuándo   COBRO? ") == cache.normalize_question("¿cuándo cobro?")


def test_la_clave_cambia_si_cambia_cualquier_parte():
    base = cache.make_key("pregunta", "headers", "hybrid", 5)
    assert base == cache.make_key("pregunta", "headers", "hybrid", 5)
    assert base != cache.make_key("pregunta", "fixed", "hybrid", 5)
    assert base != cache.make_key("pregunta", "headers", "hybrid", 3)


def test_put_no_deja_archivos_temporales():
    cache.put("answers", "abc", {"x": 1})
    assert [p.name for p in (cache.cache_path() / "answers").iterdir()] == ["abc.json"]
    assert json.loads((cache.cache_path() / "answers" / "abc.json").read_text(encoding="utf-8")) == {"x": 1}
