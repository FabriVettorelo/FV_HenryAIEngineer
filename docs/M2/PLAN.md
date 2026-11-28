# M2 — Plan de avance paso a paso

Checklist de trabajo para ir construyendo Nubbix Assist de a poco. Cada paso es chico y se entiende línea por línea antes de pasar al siguiente. Los requisitos oficiales están en [CONSIGNA.md](CONSIGNA.md).

**Forma de trabajo:** un paso por vez, explicando el código antes de escribirlo. No se avanza sin que esté entendido. Sin llamadas a APIs pagas sin autorización.

## Lo que ya sabemos del corpus

- 3 documentos × 6 secciones (`##`) = **18 secciones**, ≈2.800 caracteres cada uno (≈8.300 en total). Es un corpus muy chico.
- **Ojo con el mínimo de 20 chunks:** chunking por encabezados da exactamente 18, que no alcanza. O esa estrategia subdivide las secciones largas (repitiendo el encabezado), o el mínimo lo cumple la otra estrategia (tamaño fijo).
- Temas que cruzan documentos: crédito de capacitación (HR ↔ Finance), robo del equipo en un viaje (IT ↔ Finance).

## Decisiones pendientes (a resolver en el paso que corresponda)

| Tema | Situación | Se decide en |
| --- | --- | --- |
| ~~Dónde viven los evals de M2~~ | **Decidido:** cada módulo es una carpeta autocontenida (`m1_triage/`, `m2_rag/`…), con su propio `evals/`, `prompts/` y `tests/`; lo compartido va en `common/`. M1 ya se movió y sus 143 tests pasan. | Hecho |
| ~~Base de datos vectorial~~ | **Decidido: Chroma local**, para que quien revise pueda clonar e indexar sin credenciales. Supabase queda como mejora opcional. | Hecho |
| Búsqueda léxica con Supabase | Si el índice vive en Postgres, la léxica puede ser BM25 en Python o *full-text search* de Postgres. | Paso 9 |
| Modelo de embeddings | Propuesto: OpenAI `text-embedding-3-small` (1536 dimensiones). | Paso 5 |

## Decisiones confirmadas (material para el README final)

| Componente | Elección | Justificación / dato medido |
| --- | --- | --- |
| Modelo de embeddings | `text-embedding-3-small`, **1536 dimensiones** (confirmado con una llamada real) | Ya usamos OpenAI como proveedor principal en M1; mismo cliente y misma clave |
| Métrica de distancia | Coseno | Compara dirección y no largo del vector |
| Vector DB | Chroma local persistente | Quien revise puede clonar e indexar sin credenciales |
| Estrategia por encabezados | 1 chunk por sección `##`: 18 chunks de 273 a 557 caracteres | Cada sección es una idea completa; no cumple por sí sola el mínimo de 20 |
| Estrategia de tamaño fijo | 400 caracteres con overlap 80 (20 %): 27 chunks | 400 se parece al tamaño promedio de una sección (447); valores de la industria (800–1024 tokens) darían 1 chunk por documento |
| Chunking elegido | **headers** (por encabezados) | Mejor retrieval en las 6 comparaciones (3 búsquedas × k=3 y k=5; MRR +0,07 a +0,14); empata en generación; no parte ideas (en q19 `fixed` cortó `#it-ops`); citas por sección con nombre. Limitación: depende de que el corpus tenga secciones cortas de un solo tema |
| Búsqueda por defecto | **hybrid** (vector + BM25 con RRF, k=60, 10 candidatos por buscador) | Cumple la consigna, protege contra términos exactos (ExpenseHub, #it-ops) y con `fixed` supera a la vectorial sola (MRR 0,850 vs 0,802). Con `headers`, `vector` sola rinde igual o apenas mejor (0,944 vs 0,924; dentro del ruido). Costo idéntico: BM25 corre local y no hace llamadas a la API |
| Prompt del generador | **v2** (`generation_v2.yaml`) | Rechazos indebidos 6 → 2 sobre 102 respuestas; rechazo correcto 5/5 en ambos; corrección +0,015 a +0,073 |
| Caché | Disco, dos niveles (embeddings de preguntas y respuestas completas) | Una pregunta repetida no llama a ninguna API (5,97 s → 1,56 s; 0 líneas nuevas en metrics.jsonl). Clave = pregunta normalizada + estrategia + modo + top_k + modelos + hash del prompt + huella del índice |

## Pasos

### Fase 0 — Base

- [x] **0. Corpus colocado** en `m2_rag/data/corpus/` (3 archivos, sin modificar).
- [x] **1. Leer el corpus juntos.** Recorrer las 18 secciones y marcar a ojo dónde habrá dificultades (cruces, sinónimos, datos exactos como montos y canales de Slack). Notas en [NOTAS_CORPUS.md](NOTAS_CORPUS.md).
- [x] **2. Entender el flujo RAG de punta a punta** con un diagrama: ingesta (corpus → chunks → embeddings → índice) y consulta (pregunta → búsqueda → LLM → JSON con citas).
- [x] **3. Decidir estructura y base de datos** (tabla de arriba). Crear carpetas, `.gitignore`, `.env.example` y dependencias nuevas. Hecho: carpetas por módulo (`m1_triage/`, `m2_rag/`, `common/`), Chroma local, `chroma_db/` ignorado, variables de M2 en `.env.example`, `chromadb` y `rank-bm25` en `requirements.txt` (99 paquetes en total).

### Fase 1 — Flujo mínimo (una estrategia, búsqueda vectorial)

- [x] **4. Chunking, estrategia por encabezados** (`m2_rag/ingest/chunking.py`). 18 chunks. Leer los chunks a ojo antes de seguir.
- [x] **5. Cliente de embeddings.** Qué es un embedding, qué son las dimensiones, qué es la similitud coseno (con un ejemplo a mano). Hecho: `m2_rag/src/embeddings.py` y `m2_rag/src/similarity.py`; primera llamada real verificada (4 textos, 367 tokens, 1536 dimensiones).
- [x] **6. Almacén vectorial** (guardar y buscar). Hecho: `m2_rag/src/vector_store.py` (Chroma persistente, una colección por estrategia, coseno explícito, modelo de embeddings guardado en la colección). Verificado con vectores de juguete: el score de Chroma coincide con nuestra función de coseno.
- [x] **7. Ingesta por comando** (`ingest/ingest.py`): corpus → chunks → embeddings → índice, con metadatos (documento, sección, estrategia). Hecho: `m2_rag/ingest/ingest.py`. Corrida real: headers 18 chunks (2111 tokens), fixed 27 chunks (2696 tokens), 1536 dimensiones, ≈US$ 0,0001 en total. Calcula todos los embeddings antes de reconstruir la colección.
- [x] **8. Búsqueda vectorial + generador con citas** y contrato JSON `{user_question, system_answer, chunks_related}`. Primera consulta real. Hecho: `m2_rag/src/{retriever,generator,query}.py` y `m2_rag/prompts/generation.yaml`. Tres consultas reales (US$ 0,0005 de generación): caso feliz OK con headers; con fixed el chunk correcto quedó 3º; en el cruce de documentos el retrieval trajo las 3 secciones pero la respuesta no usó la de Finance (falla de generación, no de retrieval).

### Fase 2 — Búsqueda híbrida y segunda estrategia

- [x] **9. Búsqueda léxica** (BM25 o full-text). Hecho: `m2_rag/src/lexical.py` (BM25 con `rank_bm25`, minúsculas + sin tildes + lista de palabras vacías editable que conserva negaciones, tiempos y rangos; `use_stopwords` para medir con y sin lista). Se arma desde los chunks de la colección de Chroma.
- [x] **10. Fusión híbrida** (RRF u otra) y documentar el método. Buscar casos donde la léxica rescata a la vectorial y al revés.
- [x] **11. Estrategia A de chunking** (tamaño fijo con overlap), en su propia colección. *Adelantado:* la función `chunk_fixed_size` ya está escrita (400 caracteres, overlap 80, 27 chunks); falta indexarla en su colección y probar otras configuraciones (por ejemplo 300/60 y 600/100) con el runner. Cerrado 2026-11-28: indexada en nubbix_fixed y comparada; probar otras configuraciones (300/60, 600/100) queda OMITIDO por tiempo (no es requisito de la consigna) y se documenta como mejora futura: 400/80 no fue optimizado.

### Fase 3 — Evaluación

- [x] **12. Golden dataset** (≥25 preguntas, con los 5 tipos, chunks esperados etiquetados por estrategia). Empezarlo antes y revisarlo a mano. Hecho: 39 preguntas (7 tipos) en `m2_rag/evals/dataset.jsonl`; chunks esperados calculados desde la evidencia con `python -m m2_rag.evals.label_dataset`.
- [x] **13. Runner de retrieval:** precision@k, recall@k, hit rate y MRR. Hecho: `python -m m2_rag.evals.runner` (estrategias y modos, global y por tipo, `--details`). Corrida k=5 de 2026-11-27 anotada en la conversación; falta volcarla a docs/M2/RESULTADOS.md.
- [x] **14. Groundedness** con LLM-as-judge (prompt en YAML). Hecho: `python -m m2_rag.evals.groundedness` (juez gpt-4o-mini, prompt v1). Corrida de 2026-11-28 guardada en m2_rag/evals/results/; hallazgo clave: rechazos indebidos de q37/q38, no medidos por el puntaje.
- [x] **15. Comparar las dos estrategias** con los mismos datos y el mismo `top_k`, y decidir con números. Hecho: decisión en la tabla de arriba (headers + hybrid + prompt v2); tabla comparativa completa pendiente de volcar a docs/M2/RESULTADOS.md y README.

### Fase 4 — Cierre

- [x] **16. Rechazo honesto** (bonus): respuesta de rechazo consistente y métrica de rechazo correcto. Hecho: prompt v2 (generation_v2.yaml) mide rechazos en ambas direcciones; v2 es el predeterminado desde 2026-11-28 (v1: 6 rechazos indebidos de 102 respuestas; v2: 2; rechazo correcto 5/5 en ambos; corrección +0,015 a +0,073).
- [x] **17. Tests** (sin API) para chunking, fusión y métricas, y comprobar que los de M1 siguen pasando. Hecho: 265 tests pasan (122 de M2, sin API; 143 de M1). Cubren chunking, léxica, RRF y modos, vector store (Chroma temporal), ingesta, generador, CLI, caché, métricas de retrieval, jueces e integridad del dataset.
- [x] **18. Prueba desde cero:** borrar el índice, reingestar, consultar y evaluar. Verificar que no hay claves expuestas. Hecho 2026-11-28: índice y caché movidos, consulta sin índice falla con mensaje claro (exit 2), reingesta de ambas estrategias (US$ 0,00010), consultas reales OK y runner reproduce exactamente las MRR anteriores (0,944 / 0,924 / 0,829 headers; 0,802 / 0,850 / 0,762 fixed). Sin claves en ningún archivo (solo un 'sk-' ficticio en un test de M1). Reinstalación en venv limpio hecha 2026-11-28: `pip install -r requirements.txt` sin errores, 270 tests pasan y la CLI arranca.
- [x] **19. README final** en `docs/M2/README.md` (para quien revise), con los números reales del runner, y actualizar el índice raíz y AGENTS.md. Hecho 2026-11-28: docs/M2/README.md y docs/M2/RESULTADOS.md (misma división que M1), README raíz y AGENTS.md actualizados; tabla del README sale de `python -m m2_rag.evals.runner --generation --correctness`.
- [ ] **20. Tag `m2-entrega`.**
- [ ] *Extras, solo si sobra tiempo y con efecto medido:* re-ranking, query rewriting, UI mínima.
