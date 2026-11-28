import pytest

from m2_rag.ingest.chunking import STRATEGIES, chunk_by_headers, chunk_corpus, chunk_fixed_size

DOC = "# Título del documento\n\n## Vacaciones\nSon 14 días.\n\n## Home Office\nHay un estipendio.\n"


# --- por encabezados ---------------------------------------------------------------------------------------------

def test_headers_un_chunk_por_seccion_sin_el_titulo_del_documento():
    chunks = chunk_by_headers("doc.md", DOC)
    assert [c.section for c in chunks] == ["Vacaciones", "Home Office"]
    assert [c.chunk_id for c in chunks] == ["doc.md_0", "doc.md_1"]
    assert all(c.text.startswith("## ") and c.strategy == "headers" for c in chunks)
    assert "Título del documento" not in "".join(c.text for c in chunks)


def test_headers_mismo_resultado_con_saltos_de_linea_de_windows():
    assert chunk_by_headers("doc.md", DOC.replace("\n", "\r\n")) == chunk_by_headers("doc.md", DOC)


def test_headers_sin_secciones_no_genera_chunks():
    assert chunk_by_headers("doc.md", "# Solo título\nTexto suelto.") == []


# --- tamaño fijo -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("size, overlap", [(0, 0), (-5, 0), (100, 100), (100, 150), (100, -1)])
def test_fixed_rechaza_parametros_invalidos(size, overlap):
    with pytest.raises(ValueError):
        chunk_fixed_size("doc.md", "texto", size, overlap)


def test_fixed_el_final_de_un_chunk_se_repite_al_inicio_del_siguiente():
    texto = "".join(str(i % 10) for i in range(1000))  # sin espacios, así strip() no cambia nada
    chunks = chunk_fixed_size("doc.md", texto, size=400, overlap=80)
    assert [len(c.text) for c in chunks] == [400, 400, 360]  # inicios en 0, 320 y 640; el tercero llega al final
    for anterior, siguiente in zip(chunks, chunks[1:]):
        assert siguiente.text.startswith(anterior.text[-80:])


def test_fixed_cubre_todo_el_texto():
    texto = "abcdefghij" * 123
    chunks = chunk_fixed_size("doc.md", texto, size=100, overlap=20)
    assert chunks[0].text.startswith(texto[:10]) and chunks[-1].text.endswith(texto[-10:])


def test_fixed_texto_corto_da_un_solo_chunk_y_texto_vacio_ninguno():
    assert len(chunk_fixed_size("doc.md", "hola", 400, 80)) == 1
    assert chunk_fixed_size("doc.md", "   \n\n  ", 400, 80) == []


def test_fixed_guarda_la_seccion_solo_como_metadato():
    markdown = "# Doc\n\n## Vacaciones\n" + "a" * 50 + "\n\n## Beneficios\n" + "b" * 50
    chunks = chunk_fixed_size("doc.md", markdown, size=60, overlap=10)
    assert chunks[0].section == ""  # el primer trozo empieza antes de cualquier '## '
    assert {c.section for c in chunks} >= {"Vacaciones", "Beneficios"}
    assert all(c.strategy == "fixed" for c in chunks)


# --- corpus real -------------------------------------------------------------------------------------------------

def test_corpus_real_cantidad_de_chunks_por_estrategia():
    assert len(chunk_corpus("headers")) == 18  # 3 documentos x 6 secciones
    assert len(chunk_corpus("fixed")) == 27  # 400/80; si cambian los parámetros, hay que reetiquetar el dataset


@pytest.mark.parametrize("estrategia", sorted(STRATEGIES))
def test_los_ids_son_unicos_y_el_orden_es_reproducible(estrategia):
    chunks = chunk_corpus(estrategia)
    ids = [c.chunk_id for c in chunks]
    assert len(set(ids)) == len(ids)
    assert ids == [c.chunk_id for c in chunk_corpus(estrategia)]
    assert all(c.text.strip() for c in chunks)


def test_estrategia_desconocida_es_un_error_claro():
    with pytest.raises(ValueError, match="Estrategia desconocida"):
        chunk_corpus("semantico")
