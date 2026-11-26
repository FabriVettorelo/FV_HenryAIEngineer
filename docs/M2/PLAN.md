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

## Pasos

### Fase 0 — Base

- [x] **0. Corpus colocado** en `m2_rag/data/corpus/` (3 archivos, sin modificar).
- [x] **1. Leer el corpus juntos.** Recorrer las 18 secciones y marcar a ojo dónde habrá dificultades (cruces, sinónimos, datos exactos como montos y canales de Slack). Notas en [NOTAS_CORPUS.md](NOTAS_CORPUS.md).
- [x] **2. Entender el flujo RAG de punta a punta** con un diagrama: ingesta (corpus → chunks → embeddings → índice) y consulta (pregunta → búsqueda → LLM → JSON con citas).
- [ ] **3. Decidir estructura y base de datos** (tabla de arriba). Crear carpetas, `.gitignore`, `.env.example` y dependencias nuevas.

### Fase 1 — Flujo mínimo (una estrategia, búsqueda vectorial)

- [ ] **4. Chunking, estrategia por encabezados** (`ingest/chunking.py`). Leer los chunks a ojo antes de seguir.
- [ ] **5. Cliente de embeddings.** Qué es un embedding, qué son las dimensiones, qué es la similitud coseno (con un ejemplo a mano).
- [ ] **6. Almacén vectorial** (guardar y buscar).
- [ ] **7. Ingesta por comando** (`ingest/ingest.py`): corpus → chunks → embeddings → índice, con metadatos (documento, sección, estrategia).
- [ ] **8. Búsqueda vectorial + generador con citas** y contrato JSON `{user_question, system_answer, chunks_related}`. Primera consulta real.

### Fase 2 — Búsqueda híbrida y segunda estrategia

- [ ] **9. Búsqueda léxica** (BM25 o full-text).
- [ ] **10. Fusión híbrida** (RRF u otra) y documentar el método. Buscar casos donde la léxica rescata a la vectorial y al revés.
- [ ] **11. Estrategia A de chunking** (tamaño fijo con overlap), en su propia colección.

### Fase 3 — Evaluación

- [ ] **12. Golden dataset** (≥25 preguntas, con los 5 tipos, chunks esperados etiquetados por estrategia). Empezarlo antes y revisarlo a mano.
- [ ] **13. Runner de retrieval:** precision@k, recall@k, hit rate y MRR.
- [ ] **14. Groundedness** con LLM-as-judge (prompt en YAML).
- [ ] **15. Comparar las dos estrategias** con los mismos datos y el mismo `top_k`, y decidir con números.

### Fase 4 — Cierre

- [ ] **16. Rechazo honesto** (bonus): respuesta de rechazo consistente y métrica de rechazo correcto.
- [ ] **17. Tests** (sin API) para chunking, fusión y métricas, y comprobar que los de M1 siguen pasando.
- [ ] **18. Prueba desde cero:** borrar el índice, reingestar, consultar y evaluar. Verificar que no hay claves expuestas.
- [ ] **19. README final** en `docs/M2/README.md` (para quien revise), con los números reales del runner, y actualizar el índice raíz y AGENTS.md.
- [ ] **20. Tag `m2-entrega`.**
- [ ] *Extras, solo si sobra tiempo y con efecto medido:* re-ranking, query rewriting, UI mínima.
