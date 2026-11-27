"""Estrategias de chunking: cortan el corpus en trozos (chunks) que luego se convierten en embeddings.

Para ver los chunks que genera una estrategia:
    python -m m2_rag.ingest.chunking            # por encabezados (por defecto)
    python -m m2_rag.ingest.chunking fixed      # tamaño fijo con overlap
"""
import re
import sys
from dataclasses import dataclass
from pathlib import Path

CORPUS_DIR = Path(__file__).resolve().parent.parent / "data" / "corpus"


@dataclass(frozen=True)
class Chunk:
    """Un trozo del corpus, con los metadatos necesarios para citarlo."""

    chunk_id: str  # único: documento + número de orden, por ejemplo "hr_policies.md_1"
    source: str  # documento de origen, por ejemplo "hr_policies.md"
    section: str  # título de la sección, por ejemplo "Home Office"
    strategy: str  # estrategia que lo generó
    text: str  # contenido del chunk (el texto que se convierte en embedding)


def chunk_by_headers(source: str, markdown: str) -> list[Chunk]:
    """Un chunk por cada sección que empieza con '## '. El título del documento ('# ...') no es un chunk."""
    markdown = markdown.replace("\r\n", "\n")  # mismo resultado con saltos de línea de Windows o Linux
    trozos = re.split(r"(?m)^(?=## )", markdown)  # corta justo antes de cada línea que empieza con '## '
    secciones = [t.strip() for t in trozos if t.startswith("## ")]  # descarta lo que hay antes de la primera sección

    return [
        Chunk(
            chunk_id=f"{source}_{numero}",
            source=source,
            section=seccion.splitlines()[0].removeprefix("## "),
            strategy="headers",
            text=seccion,
        )
        for numero, seccion in enumerate(secciones)
    ]


def _section_at(markdown: str, position: int) -> str:
    """Título de la sección '## ' en la que cae una posición del texto ('' si es antes de la primera)."""
    titulo = ""
    for encabezado in re.finditer(r"(?m)^## (.+)$", markdown):
        if encabezado.start() > position:
            break
        titulo = encabezado.group(1)
    return titulo


def chunk_fixed_size(source: str, markdown: str, size: int = 400, overlap: int = 80) -> list[Chunk]:
    """Trozos de `size` caracteres; cada uno repite los últimos `overlap` caracteres del anterior.

    No mira encabezados: puede cortar a mitad de frase. El overlap hace que lo que queda cortado al final de un
    chunk aparezca completo al principio del siguiente. La sección se guarda solo como metadato (no entra en el texto).
    """
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError(f"Parámetros inválidos: size={size}, overlap={overlap} (se exige 0 <= overlap < size)")
    markdown = markdown.replace("\r\n", "\n")
    paso = size - overlap  # cuánto avanza el inicio entre un chunk y el siguiente

    chunks: list[Chunk] = []
    inicio = 0
    while True:
        fin = inicio + size
        crudo = markdown[inicio:fin]
        texto = crudo.strip()
        if texto:  # evita chunks vacíos (solo espacios o saltos de línea)
            primer_caracter = inicio + len(crudo) - len(crudo.lstrip())
            chunks.append(
                Chunk(
                    chunk_id=f"{source}_{len(chunks)}",
                    source=source,
                    section=_section_at(markdown, primer_caracter),
                    strategy="fixed",
                    text=texto,
                )
            )
        if fin >= len(markdown):  # este chunk ya llegó al final: otro sería solo una copia de su cola
            break
        inicio += paso
    return chunks


STRATEGIES = {"headers": chunk_by_headers, "fixed": chunk_fixed_size}  # se elige por nombre


def chunk_corpus(strategy: str, corpus_dir: Path = CORPUS_DIR) -> list[Chunk]:
    """Aplica una estrategia a todos los documentos .md del corpus (en orden alfabético, para que sea reproducible)."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Estrategia desconocida: {strategy!r}. Opciones: {sorted(STRATEGIES)}")
    chunks: list[Chunk] = []
    for archivo in sorted(corpus_dir.glob("*.md")):
        chunks.extend(STRATEGIES[strategy](archivo.name, archivo.read_text(encoding="utf-8")))
    return chunks


if __name__ == "__main__":
    estrategia = sys.argv[1] if len(sys.argv) > 1 else "headers"
    for chunk in chunk_corpus(estrategia):
        print(f"{chunk.chunk_id:26} {len(chunk.text):4} car.  {chunk.section}")
