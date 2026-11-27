"""Búsqueda léxica con BM25: puntúa los chunks por las palabras que comparten con la pregunta.

Complementa a la búsqueda vectorial: encuentra términos exactos (#it-ops, ExpenseHub, USD 500) que un embedding
puede diluir, pero no entiende sinónimos ("plata" no encuentra "estipendio").
"""
import re
import unicodedata

import chromadb
from rank_bm25 import BM25Okapi

from m2_rag.src.vector_store import SearchHit

# Palabras vacías: aparecen en casi cualquier texto y no distinguen un chunk de otro. Se descartan antes de buscar.
# Editar esta lista cambia el resultado: medirlo con el golden dataset (use_stopwords=False compara sin ella).
# Quedan FUERA a propósito las palabras que cambian el sentido en este corpus: negaciones, tiempos y rangos
# ("no se reembolsan", "antes del día 25", "4 días o más", "entre USD 200 y 2000", "sin", "hasta", "desde").
STOPWORDS_TEXT = """
el la los las un una unos unas lo al del
de a en y o u e con por para como que si se su sus mi mis tu tus nos le les me te
es son fue ser esta este esto estas estos ese esa eso esos esas
ya muy pero porque cual cuales quien quienes donde cuando
cuanto cuanta cuantos cuantas
puedo puede pueden tengo tiene tienen hay hacer
yo nosotros ellos ella
"""


def normalize(text: str) -> str:
    """Minúsculas y sin tildes: 'Rendición' y 'rendicion' pasan a ser la misma palabra."""
    descompuesto = unicodedata.normalize("NFD", text.lower())  # 'é' -> 'e' + tilde suelta
    return "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")  # descarta las tildes sueltas


STOPWORDS = frozenset(normalize(STOPWORDS_TEXT).split())


def tokenize(text: str, use_stopwords: bool = True) -> list[str]:
    """Separa en palabras (letras y números). '#it-ops' queda como ['it', 'ops']; 'USD 500' como ['usd', '500']."""
    palabras = re.findall(r"\w+", normalize(text))
    return [p for p in palabras if p not in STOPWORDS] if use_stopwords else palabras


class LexicalIndex:
    """Índice BM25 en memoria, armado con los chunks de una colección de Chroma."""

    def __init__(self, chunks: list[SearchHit], use_stopwords: bool = True):
        if not chunks:
            raise ValueError("No se puede armar el índice léxico: la colección está vacía.")
        self.chunks = chunks
        self.use_stopwords = use_stopwords
        self.bm25 = BM25Okapi([tokenize(chunk.text, use_stopwords) for chunk in chunks])

    @classmethod
    def from_collection(cls, coleccion: chromadb.Collection, use_stopwords: bool = True) -> "LexicalIndex":
        datos = coleccion.get(include=["documents", "metadatas"])
        chunks = [
            SearchHit(chunk_id=i, source=m["source"], section=m["section"], strategy=m["strategy"], text=t, score=0.0)
            for i, t, m in zip(datos["ids"], datos["documents"], datos["metadatas"])
        ]
        return cls(chunks, use_stopwords)

    def search(self, question: str, top_k: int) -> list[SearchHit]:
        """Los `top_k` chunks con más palabras en común con la pregunta (score = puntaje BM25, no un coseno).

        Solo devuelve chunks con puntaje mayor que 0: si la pregunta no comparte palabras con ninguno, devuelve [].
        """
        palabras = tokenize(question, self.use_stopwords)
        if not palabras:
            return []
        puntajes = self.bm25.get_scores(palabras)
        orden = sorted(range(len(self.chunks)), key=lambda i: -puntajes[i])  # empate: se mantiene el orden original
        return [
            SearchHit(**{**self.chunks[i].__dict__, "score": float(puntajes[i])})
            for i in orden[:top_k]
            if puntajes[i] > 0
        ]
