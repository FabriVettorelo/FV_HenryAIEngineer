# M2 — Nubbix Assist: asistente RAG sobre la documentación interna

[← Volver al índice del proyecto](../../README.md) · Evidencia: [RESULTADOS.md](RESULTADOS.md) · Consigna: [CONSIGNA.md](CONSIGNA.md) · Versión entregada: tag `m2-entrega`

Proyecto Integrador del Módulo 2 de AI Engineering de Henry. La instalación y las variables de entorno comunes están en el [README raíz](../../README.md#instalación).

**Nubbix Assist** responde preguntas de los empleados de Nubbix sobre **HR, IT y Finance** usando solo la documentación oficial (3 documentos, 18 secciones). Es un sistema **RAG** (*retrieval-augmented generation*): primero recupera los fragmentos relevantes con una búsqueda **híbrida** (vectorial más léxica) y después un LLM redacta la respuesta **citando los fragmentos** que usó. Si la documentación no contiene la respuesta, lo dice en lugar de inventarla.

## Cómo funciona

```text
INGESTA  (python -m m2_rag.ingest.ingest --strategy headers|fixed)      escribe el índice
  corpus (.md) ──► chunking ──► embeddings (OpenAI) ──► Chroma (una colección por estrategia, persistida en disco)

CONSULTA (python -m m2_rag.src.query "…")                                 solo lee el índice
  pregunta ──► ¿en caché? ──sí──► JSON
                  │ no
                  ▼
        embedding de la pregunta ─► búsqueda vectorial (10 candidatos) ┐
        BM25 sobre los chunks ────► búsqueda léxica   (10 candidatos) ┴─► fusión RRF ─► top_k ─► LLM ─► JSON con citas
```

- **Ingesta y consulta son procesos separados.** La ingesta construye el índice; la consulta solo lo lee. Consultar no reindexa.
- **El mismo modelo de embeddings para indexar y consultar.** El nombre del modelo se guarda en la colección y se comprueba al abrirla: si no coincide, falla con un mensaje claro en vez de comparar vectores incompatibles.
- **Los fragmentos y la pregunta viajan separados** en el mensaje al modelo (`<fragmentos>`, `<pregunta>`) y las etiquetas que escriba el usuario se eliminan. El modelo recibe la orden de ignorar pedidos de cambiar sus reglas.
- **Una colección por estrategia** (`nubbix_headers`, `nubbix_fixed`), para comparar las dos con las mismas preguntas.

### Contrato de salida

La CLI imprime por **stdout únicamente un JSON** (los avisos salen por stderr):

```json
{
  "user_question": "¿Hasta qué día puedo cargar una rendición de gastos?",
  "system_answer": "Puedes cargar una rendición de gastos hasta el día 25 de cada mes. Las rendiciones ingresadas después del día 25 se procesarán en el ciclo de pagos del mes siguiente [finance_processes.md_0].",
  "chunks_related": [
    {
      "chunk_id": "finance_processes.md_0",
      "source": "finance_processes.md",
      "section": "Reintegro de Gastos y Viáticos",
      "content": "## Reintegro de Gastos y Viáticos\nLos gastos operativos, viajes corporativos…",
      "score": 0.0328,
      "cited": true
    }
  ]
}
```

| Campo | Significado |
| --- | --- |
| `user_question` | La pregunta, tal como llegó. |
| `system_answer` | La respuesta. Cita cada dato con `[chunk_id]`. Si no hay respuesta en la documentación, es exactamente `No encontré esa información en la documentación oficial de Nubbix.` |
| `chunks_related` | **Todos** los chunks recuperados, del más al menos relevante (el ejemplo muestra solo el primero y con su `content` recortado; `top_k` por defecto es 5). |
| `chunks_related[].cited` | `true` si la respuesta cita ese chunk. Una cita a un id que no se recuperó se informa por stderr. |
| `chunks_related[].score` | Con búsqueda híbrida es el **puntaje RRF** (alrededor de 0,03): sirve para ordenar, **no es una confianza ni un coseno**. Con `--mode vector` es la similitud coseno (de 0 a 1) y con `--mode lexical`, el puntaje BM25. |

## Estructura de M2

```text
├── m2_rag/
│   ├── data/corpus/          # los 3 documentos, sin modificar
│   ├── ingest/
│   │   ├── chunking.py       # las dos estrategias de chunking
│   │   └── ingest.py         # corpus → chunks → embeddings → Chroma (un comando por estrategia)
│   ├── src/
│   │   ├── query.py          # CLI de consulta (pregunta → JSON con citas) y caché de respuestas
│   │   ├── retriever.py      # búsqueda vectorial, léxica o híbrida (RRF)
│   │   ├── lexical.py        # BM25: normalización, palabras vacías, índice en memoria
│   │   ├── vector_store.py   # Chroma persistente, una colección por estrategia
│   │   ├── embeddings.py     # cliente de embeddings (registra tokens y costo)
│   │   ├── generator.py      # arma el mensaje, llama al LLM y extrae las citas
│   │   ├── cache.py          # caché en disco (embeddings de preguntas y respuestas)
│   │   └── similarity.py     # coseno a mano (didáctico: Chroma calcula el suyo al buscar; solo lo usan los tests)
│   ├── prompts/              # generation.yaml (v1), generation_v2.yaml (v2, el predeterminado), groundedness_judge.yaml, correctness_judge.yaml
│   ├── evals/
│   │   ├── dataset.jsonl     # golden dataset: 39 preguntas
│   │   ├── label_dataset.py  # calcula los chunks esperados de cada estrategia desde la evidencia
│   │   ├── runner.py         # evals por comando (retrieval; con flags, también generación)
│   │   ├── retrieval_metrics.py, groundedness.py, correctness.py, judge.py
│   │   └── results/          # corridas guardadas (respuestas, afirmaciones del juez, veredictos)
│   └── tests/                # pytest sin API
├── common/                   # compartido con M1: cliente de OpenAI, métricas, LLMResponse
└── data/metrics.jsonl        # una línea por llamada a la API (generación, jueces y embeddings)
```

El índice (`m2_rag/chroma_db/`) y la caché (`m2_rag/cache/`) se generan localmente y **no se suben a Git**.

## Uso

Requiere `OPENAI_API_KEY` en el `.env` (ver [README raíz](../../README.md#instalación)); la clave necesita permiso para *Embeddings* y *Chat completions*.

### 1. Indexar (una vez por estrategia)

```bash
python -m m2_rag.ingest.ingest --strategy headers
python -m m2_rag.ingest.ingest --strategy fixed
```

Corre de cero y reemplaza el índice de esa estrategia. Si la API falla, el índice anterior queda intacto (primero se calculan todos los embeddings y recién después se reconstruye la colección). Para ver los chunks sin indexar: `python -m m2_rag.ingest.chunking headers`.

### 2. Consultar

```bash
python -m m2_rag.src.query "¿Hasta qué día puedo cargar una rendición de gastos?"
python -m m2_rag.src.query "¿Cuántos días de vacaciones tengo?" --strategy fixed --mode vector --top-k 3
python -m m2_rag.src.query "…" --no-cache        # fuerza una consulta nueva
```

| Opción | Valores | Por defecto |
| --- | --- | --- |
| `--strategy` | `headers`, `fixed` | `headers` |
| `--mode` | `hybrid`, `vector`, `lexical` | `hybrid` |
| `--top-k` | cantidad de chunks | variable `TOP_K` (5) |
| `--no-cache` | ignora la caché | usa la caché |

Códigos de salida: `0` correcto, `1` pregunta inválida (vacía o de más de 1000 caracteres), `2` falla del servicio (índice inexistente, API caída, etc.).

**Caché.** Una pregunta repetida se responde desde `m2_rag/cache/` sin llamar a ninguna API (la CLI avisa por stderr). La clave incluye estrategia, modo, `top_k`, modelos, el texto del prompt y una huella del índice: si editás el prompt o reindexás con otro contenido, las respuestas viejas dejan de usarse. Se apaga con `CACHE_ENABLED=false`; para vaciarla, borrar la carpeta.

### 3. Evaluar

```bash
python -m m2_rag.evals.runner                           # retrieval: 2 estrategias × 3 búsquedas (casi gratis)
python -m m2_rag.evals.runner --modes lexical           # solo léxico: no llama a ninguna API
python -m m2_rag.evals.runner --strategies headers --k 3 --details
python -m m2_rag.evals.runner --generation --correctness   # además groundedness, rechazo correcto y corrección (llama al LLM)
python -m m2_rag.evals.label_dataset                    # recalcula los chunks esperados si cambia el corpus o el chunking
```

Sin flags, el runner solo mide retrieval (no llama al LLM); con `--generation` y `--correctness` llama al modelo y juez (unos US$ 0,035, ver [costos](#costos)).

### 4. Tests

```bash
pytest m2_rag        # 127 tests, sin API ni costo
pytest               # todos los módulos
```

## Estrategias de chunking y comparación

| | A: tamaño fijo | B: por encabezados |
| --- | --- | --- |
| Qué hace | Trozos de 400 caracteres; cada uno repite los últimos 80 del anterior | Un chunk por cada sección `##` |
| Por qué | 400 ≈ tamaño medio de una sección (447). El solape evita que una frase cortada quede a medias. Los tamaños habituales (800 a 1024 tokens) darían 1 chunk por documento en un corpus tan corto. | Cada sección es una idea completa con título: el chunk se entiende solo y la cita es legible. |
| Chunks | **27** (152 a 400 caracteres) | **18** (273 a 557 caracteres) |

El requisito de "al menos 20 chunks con una estrategia" lo cumple la A. Sus parámetros (400/80) **no se optimizaron**.

### Comparación (mismo dataset, mismo `top_k = 5`, búsqueda híbrida)

34 preguntas con respuesta en el corpus (de 39), corrida `python -m m2_rag.evals.runner --generation --correctness` del 2026-11-28.

| Métrica | A: fixed | B: headers |
| --- | :---: | :---: |
| Precision@5 | 0,241 | 0,241 |
| Recall@5 | 0,968 | **1,000** |
| Hit rate@5 | 1,00 | 1,00 |
| MRR | 0,850 | **0,924** |
| Nº de chunks | 27 | 18 |

**Decisión: `headers`.** Gana en retrieval en las tres búsquedas y con `top_k` 3 y 5 (MRR de 0,07 a 0,14 por encima; [detalle](RESULTADOS.md#3-retrieval)), no parte las ideas (con `fixed` una respuesta citó `#it-op` porque el corte partió `#it-ops`) y sus citas apuntan a secciones con nombre. La precision es igual porque casi todas las preguntas tienen un solo chunk esperado y se recuperan 5 (techo ≈ 0,24): se lee junto con el recall. **Trade-off:** `headers` genera menos chunks y su ventaja depende de que este corpus tiene secciones cortas de un solo tema; con documentos largos o sin encabezados convendría `fixed`.

## Búsqueda híbrida y fusión

- **Vectorial:** la pregunta se convierte en un embedding y Chroma devuelve los chunks más cercanos por **distancia coseno**. Encuentra significado ("plata para internet" → "estipendio de conectividad").
- **Léxica (BM25):** puntúa los chunks por las palabras que comparten con la pregunta, dando más peso a las raras (`ExpenseHub`, `#it-ops`). Pasa a minúsculas, quita tildes y descarta palabras vacías; la lista es una constante editable que **conserva las que cambian el sentido** (`no`, `sin`, `antes`, `hasta`, `desde`, `más`, `menos`, `entre`).
- **Fusión: Reciprocal Rank Fusion.** Cada buscador entrega 10 candidatos y aporta `1 / (60 + puesto)` a cada chunk; se suman los aportes y se recortan a `top_k`. Usa el **puesto** y no el puntaje, porque el coseno (0 a 1) y BM25 (puede pasar de 5) no se pueden sumar. Un chunk que ambos encuentran le gana a uno que solo uno puso primero; el empate lo gana el mejor en la lista vectorial.

Con `fixed` el híbrido supera a la vectorial sola (MRR 0,850 contra 0,802); con `headers` la vectorial rinde igual o apenas mejor (0,944 contra 0,924, dentro del ruido). Se dejó **la híbrida por defecto**: cumple la consigna, protege contra términos exactos y no cuesta más (BM25 corre local). Los casos concretos donde la léxica rescata a la vectorial y donde estorba están en [RESULTADOS](RESULTADOS.md#35-dónde-la-léxica-rescata-a-la-vectorial-y-al-revés).

## Evaluación

**Golden dataset** (`m2_rag/evals/dataset.jsonl`): 39 preguntas de 7 tipos (directas, sinónimos, cruce de documentos, distractores, casos borde, adversariales y fuera de alcance). Las propuso el asistente de IA y las revisó el autor una por una contra el corpus; los chunks esperados de cada estrategia se calculan desde la frase exacta del corpus que respalda cada respuesta ([detalle](RESULTADOS.md#1-golden-dataset-m2_ragevalsdatasetjsonl)).

**Retrieval y generación se miden por separado:** retrieval con precision@k, recall@k, hit rate y MRR; generación con **groundedness** (un juez LLM separa la respuesta en afirmaciones y marca las no respaldadas por los chunks), **rechazo correcto** (de las 5 preguntas sin respuesta en el corpus, cuántas terminan en la frase exacta de rechazo) y, como extra, **corrección** contra la respuesta esperada (porque una respuesta puede estar bien respaldada y aun así ser errónea).

### Resultados (`top_k = 5`, búsqueda híbrida, prompt v2)

| Métrica | A: fixed | B: headers |
| --- | :---: | :---: |
| Precision@5 | 0,241 | 0,241 |
| Recall@5 | 0,968 | 1,000 |
| Hit rate@5 | 1,00 | 1,00 |
| MRR | 0,850 | 0,924 |
| Groundedness | 0,992 | 0,985 |
| Rechazo correcto (bonus) | 5/5 | 5/5 |
| Rechazos indebidos (de 34) | 1 | 1 |
| Corrección (juez) | 0,926 | 0,912 |

**Lectura:** el retrieval distingue claramente las estrategias; la generación no (todo entre 0,91 y 0,99, diferencias de una o dos preguntas). El groundedness muestra que el modelo no inventa datos ni citas (0 citas inventadas). Los jueces son ruidosos: sirven para comparar y encontrar fallos a leer a mano, no como valores absolutos, y las cifras de generación varían entre corridas (hasta unas 0,06 de corrección en lo medido), mientras que las de retrieval son deterministas ([calibración y límites](RESULTADOS.md#6-corrección-contra-la-respuesta-esperada)).

**Fallos conocidos:** q15 (notebook rota: respuesta incompleta), q37 (premisa falsa: con búsqueda híbrida todavía rechaza en lugar de corregir), q35 (inferencia sin vocabulario común) y q02 ("hasta" en vez de "antes del día 25"). Detalle en [RESULTADOS](RESULTADOS.md#fallos-reales-revisados-a-mano-sobre-las-respuestas-del-prompt-v1).

## Rechazo honesto (bonus)

Cuando los fragmentos no tratan lo que se pregunta, el sistema responde exactamente `No encontré esa información en la documentación oficial de Nubbix.` (frase fija, para medirla). Las 5 preguntas sin respuesta del dataset se rechazan bien con las dos estrategias (5/5). El prompt v1 además rechazaba preguntas que sí tenían respuesta (premisas falsas); el v2 bajó esos casos de 6 a 2 sobre 102 respuestas ([detalle](RESULTADOS.md#4-generación-prompt-v1-contra-v2)).

Ejemplo real (`python -m m2_rag.src.query "¿Nubbix tiene gimnasio para los empleados?"`): `system_answer` es la frase de rechazo y ningún chunk figura como citado (`cited: false` en los cinco recuperados). El puntaje léxico no sirve como señal de "no sé" (una pregunta fuera de alcance igual encuentra chunks por palabras sueltas como "empleados"): el rechazo lo decide el modelo con el prompt.

## Decisiones

Chunking y búsqueda: ver las secciones anteriores. El resto:

| Componente | Elección | Por qué |
| --- | --- | --- |
| Embeddings | `text-embedding-3-small` (1536 dim.), distancia coseno | Mismo proveedor y clave que M1; la distancia compara dirección y no largo. |
| Base vectorial | Chroma local persistente | Quien revise puede clonar e indexar sin credenciales extra. |
| Generación | `gpt-4o-mini`, temperatura 0, 500 tokens, prompt v2 | Ya usado en M1; temperatura 0 pide respuestas estables; el v2 rechaza menos de más. |
| Jueces | `gpt-4o-mini`, temperatura 0 | Sin sumar un proveedor (límite: misma familia que el generador). |
| Caché | Disco, dos niveles | Una pregunta repetida no vuelve a pagar la API. |

## Costos

Cada llamada a la API (generación, jueces y embeddings) se registra en `data/metrics.jsonl`. El costo es `tokens de entrada × precio de entrada + tokens de salida × precio de salida` (tabla de precios en `common/metrics.py`, precios de lista de OpenAI consultados el 2026-11-27).

| Concepto | Valor medido |
| --- | --- |
| Indexar el corpus | US$ 0,00004 (`headers`) y 0,00005 (`fixed`) |
| Una consulta (`headers`, `top_k` 5) | ≈ 1035 tokens de entrada y 42 de salida: **≈ US$ 0,00018** |
| Una consulta repetida (caché) | US$ 0 |
| Evaluación completa de 2 estrategias | ≈ US$ 0,035 |

La generación es el 99,8% del costo por consulta. Proyección sin caché: **10.000 consultas por mes ≈ US$ 1,80; 100.000 ≈ US$ 18**. La búsqueda híbrida cuesta lo mismo que la vectorial. Detalle y palancas para bajar el costo en [RESULTADOS](RESULTADOS.md#7-costos-medidos).

## Parámetros

| Parámetro | Valor | Dónde |
| --- | --- | --- |
| Modelo de embeddings | `text-embedding-3-small` | variable `EMBEDDING_MODEL` |
| Carpeta del índice | `./m2_rag/chroma_db` | variable `CHROMA_PERSIST_DIR` |
| Chunks recuperados | 5 | variable `TOP_K` o `--top-k` |
| Candidatos por buscador / constante RRF | 10 / 60 | `CANDIDATES` y `RRF_K` en `m2_rag/src/retriever.py` |
| Chunk fijo | 400 caracteres, solape 80 | `chunk_fixed_size` en `m2_rag/ingest/chunking.py` |
| Generación: modelo, temperatura, máx. tokens | `gpt-4o-mini`, 0, 500 | `m2_rag/src/generator.py` |
| Caché | activa; `./m2_rag/cache` | variables `CACHE_ENABLED` y `CACHE_DIR` |

## Seguridad

- Las claves se leen del entorno (`.env`, ignorado por Git); `.env.example` solo tiene valores de ejemplo. Se comprobó que la clave real no aparece en ningún otro archivo del proyecto.
- **La pregunta es entrada no confiable:** va en un bloque separado de las instrucciones, se eliminan las etiquetas que intenten romper esa separación y el prompt ordena ignorar pedidos de cambiar las reglas (la inyección q36 se rechaza con las dos estrategias).
- El modelo **solo responde con lo recuperado**; no ejecuta ninguna acción.

## Limitaciones principales

- **Dataset chico** (34 preguntas respondibles) y **corpus corto y sintético**: la conclusión sólida es la del retrieval; la de generación es un empate. La ventaja de `headers` depende de secciones cortas de un solo tema.
- **Jueces de la misma familia que el generador**, con ruido comprobado.
- **Valores sin optimizar:** chunk fijo (400/80), `top_k`, `RRF_K`.
- **BM25 sin raíz de palabras** (`rendición` no encuentra `rendiciones`) y con ruido en preguntas fuera de alcance.
- **Con búsqueda híbrida el `score` es ordinal**, no una confianza.
- **Caché de un solo servidor** y sin vencimiento: solo reconoce la misma pregunta con otras mayúsculas o espacios, no paráfrasis.

Detalle de límites de la medición y de escala en [RESULTADOS](RESULTADOS.md#9-límites-de-la-medición).

## Uso de IA en el desarrollo

El proyecto se construyó con **Claude (Claude Code)** como asistente, en pasos pequeños y con revisión humana: la IA proponía y explicaba cada pieza, y yo decidía, ejecutaba y revisaba los resultados. Las decisiones se tomaron con mediciones (los tamaños del chunk fijo, la lista de palabras vacías, el prompt v2 y la caché salieron de preguntar, probar y medir), y las preguntas del golden dataset las propuso el asistente y las revisé una por una contra el corpus.

## Consigna oficial

La consigna y el checklist de trabajo están en [CONSIGNA.md](CONSIGNA.md) (documento de trabajo con las casillas marcadas durante el desarrollo).
