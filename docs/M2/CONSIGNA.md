# Nubbix Assist — Asistente de conocimiento interno (RAG)

> **Rutas:** las carpetas que menciona este documento (`ingest/`, `src/`, `prompts/`, `evals/`) se crean **dentro de `m2_rag/`** (por ejemplo `m2_rag/evals/runner.py`), y el corpus está en `m2_rag/data/corpus/`.

> **Documento de trabajo (consigna + checklist de M2).** Es el brief armado con los requisitos del módulo; sirve para seguir qué falta y se actualiza marcando las casillas. El README definitivo para quien revise y califique (qué se hizo y cómo ejecutarlo) se escribe al final en `docs/M2/README.md`.

> Proyecto Integrador · AI Engineering (Henry) · **Módulo 2**
> Continuación del servicio de triage de tickets del Módulo 1.

Chatbot que responde preguntas de los empleados de **Nubbix** (SaaS de gestión para pymes de LATAM, 350 empleados) a partir de la documentación oficial de HR, IT y Finance, **citando siempre los chunks que usó como fuente**.

---

## 📌 Índice

1. [Contexto](#-contexto)
2. [Objetivos](#-objetivos)
3. [Corpus](#-corpus)
4. [Estructura del repositorio](#-estructura-del-repositorio)
5. [Setup y uso](#-setup-y-uso)
6. [Formato de salida (contrato JSON)](#-formato-de-salida-contrato-json)
7. [Decisiones técnicas](#-decisiones-técnicas)
8. [Estrategias de chunking y comparación](#-estrategias-de-chunking-y-comparación)
9. [Golden dataset](#-golden-dataset)
10. [Evaluación (retrieval + generación)](#-evaluación)
11. [Rechazo honesto (bonus)](#-rechazo-honesto-bonus)
12. [Extra credits (opcional)](#-extra-credits-opcional)
13. [Limitaciones conocidas](#-limitaciones-conocidas)
14. [Uso de IA en el desarrollo](#-uso-de-ia-en-el-desarrollo)
15. [Checklist de entrega](#-checklist-de-entrega)
16. [Hoja de ruta sugerida](#-hoja-de-ruta-sugerida)
17. [Errores comunes a evitar](#-errores-comunes-a-evitar)

---

## 🧭 Contexto

El conocimiento interno de Nubbix (políticas de HR, manual de IT, procesos de Finance) está disperso en PDFs, wikis y mails. People e IT pierden horas respondiendo las mismas preguntas, y las respuestas no siempre coinciden con la política vigente.

**Nubbix Assist** resuelve esto con un pipeline **RAG**: recupera los fragmentos relevantes de la documentación oficial y genera una respuesta basada **solo** en ellos, con citas rastreables.

> Se pueden reutilizar componentes del M1 (cliente LLM, registro de métricas, estructura de evals). Recomendado, no obligatorio.

---

## 🎯 Objetivos

| # | Objetivo | Por qué importa |
|---|----------|-----------------|
| 1 | **Pipeline de ingesta reproducible**: procesar corpus → chunking justificado → embeddings. Ingesta y consulta son **procesos separados**. | El índice se construye una vez por comando y se consulta las veces que haga falta. |
| 2 | **Vector DB + búsqueda híbrida** (léxica + vectorial). | La vectorial falla con términos exactos (plataformas, montos, canales de Slack); la léxica falla con sinónimos. |
| 3 | **Decidir con datos**: comparar 2 estrategias de chunking con métricas de retrieval. | Es un **entregable central**, no un anexo. |
| 4 | **Evaluar por etapas**: precision/recall del retrieval + groundedness de la generación. | Si responde mal, hay que saber **qué etapa** falla. |

---

## 📚 Corpus

Tres documentos Markdown en `data/corpus/` (provistos por Henry, **sin modificar**):

| Documento | Contenido |
|-----------|-----------|
| `hr_policies.md` | Licencias y vacaciones, home office, ausentismo, cumpleaños, feriados y beneficios. |
| `it_manual.md` | Accesos y permisos, equipos, contraseñas y MFA, seguridad de datos, mesa de ayuda y offboarding. |
| `finance_processes.md` | Reintegros y viáticos, compras, pago de haberes, capacitación, bonos y facturación. |

⚠️ Los documentos están organizados por secciones con encabezados y **algunos temas cruzan documentos** (ej.: el crédito de capacitación aparece en HR y su rendición en Finance). Tenerlo en cuenta en el chunking y en el golden dataset.

---

## 🗂️ Estructura del repositorio

```
nubbix-assist/
├── data/
│   └── corpus/                 # hr_policies.md, it_manual.md, finance_processes.md
├── ingest/
│   ├── ingest.py               # CLI: corpus → chunks → embeddings → Chroma
│   └── chunking.py             # Estrategias A y B (seleccionables por parámetro)
├── src/
│   ├── embeddings.py           # Cliente de embeddings (mismo modelo para indexar y consultar)
│   ├── vector_store.py         # Acceso a Chroma persistente
│   ├── lexical.py              # Búsqueda léxica (ej. BM25)
│   ├── retriever.py            # Retriever híbrido (fusión, ej. RRF)
│   ├── generator.py            # LLM + armado de respuesta con citas
│   └── query.py                # CLI/endpoint: pregunta → JSON
├── prompts/
│   ├── generation.yaml         # Prompt de generación
│   └── groundedness_judge.yaml # Prompt del juez LLM
├── evals/
│   ├── dataset.jsonl           # Golden dataset (≥25 preguntas)
│   └── runner.py               # Suite de evals ejecutable por comando
├── .env.example
├── .gitignore                  # Ignorar índice persistido, .env, venv
├── requirements.txt
└── README.md
```

| Entregable | Ubicación | Contenido mínimo |
|------------|-----------|------------------|
| Corpus | `data/corpus/` | Los 3 documentos sin modificar (o instrucciones de descarga). |
| Pipeline de ingesta | `ingest/` | Corre de cero al índice completo; estrategia por parámetro; indexa cada chunk con metadatos (documento, sección, estrategia). |
| Índice | Chroma local persistente (o DB gestionada) | Persistido: consultar ≠ reindexar. **Una colección por estrategia.** |
| Servicio de consulta | `src/` (CLI o endpoint) | Búsqueda híbrida con fusión documentada; LLM usa solo chunks recuperados; devuelve JSON con citas. |
| Prompts | `prompts/*.yaml` | Generación + juez de groundedness fuera del código. |
| Golden dataset | `evals/dataset.jsonl` | ≥25 preguntas con chunks esperados etiquetados (por estrategia). Incluye difíciles. |
| Suite de evals | `evals/runner.py` | Script por comando (no framework de testing). Retrieval y generación por separado, para cada estrategia. |
| Comparación de chunking | Este README | Tabla con métricas de ambas estrategias (mismo dataset, mismo top_k) + decisión justificada. |
| Configuración | `.env.example`, `requirements.txt` | Variables documentadas (sin credenciales reales); dependencias declaradas. |

---

## ⚙️ Setup y uso

### 1. Instalación

```bash
git clone <URL_DEL_REPO>
cd nubbix-assist
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # completar las claves
```

### 2. Variables de entorno (`.env.example`)

```env
# TODO: ajustar según el proveedor elegido
LLM_API_KEY=
LLM_MODEL=
EMBEDDING_MODEL=
CHROMA_PERSIST_DIR=./chroma_db
TOP_K=5
```

### 3. Ingesta (una vez por estrategia)

```bash
python -m ingest.ingest --strategy fixed      # TODO: nombre real de la estrategia A
python -m ingest.ingest --strategy headers    # TODO: nombre real de la estrategia B
```

### 4. Consulta

```bash
python -m src.query "¿Hasta qué día del mes puedo cargar una rendición de gastos?" --strategy headers
```

### 5. Evals

```bash
python -m evals.runner --strategy all --top-k 5
```

---

## 📤 Formato de salida (contrato JSON)

Cada respuesta respeta el contrato `{user_question, system_answer, chunks_related}`. Cada chunk citado debe permitir rastrear su documento de origen y su contenido.

```json
{
  "user_question": "¿Hasta qué día del mes puedo cargar una rendición de gastos?",
  "system_answer": "Las rendiciones se cargan en ExpenseHub antes del día 25 de cada mes; las que se ingresan después se procesan en el ciclo de pagos del mes siguiente [finance_processes.md_0].",
  "chunks_related": [
    {
      "chunk_id": "finance_processes.md_0",
      "source": "finance_processes.md",
      "content": "## Reintegro de Gastos y Viáticos\n...",
      "score": 0.87
    }
  ]
}
```

> Campos adicionales (ej. `section`, `strategy`) son opcionales y los defino yo.
> ✅ Verificar que el JSON sea consumible por otro sistema sin transformaciones.

---

## 🛠️ Decisiones técnicas

> Completar a medida que se toman. Documentar **qué** y **por qué**.

| Componente | Elección | Justificación |
|------------|----------|---------------|
| Modelo de embeddings | _TODO_ (nombre, **dimensiones**) | _TODO_ |
| Métrica de distancia | _TODO_ (ej. coseno) | _TODO_ |
| Vector DB | Chroma persistente _(TODO confirmar)_ | _TODO_ |
| Búsqueda léxica | _TODO_ (ej. BM25) | _TODO_ |
| Método de fusión híbrida | _TODO_ (ej. RRF con k=60 / suma ponderada α=…) | _TODO_ |
| LLM de generación | _TODO_ | _TODO_ |
| LLM juez | _TODO_ | _TODO_ |
| top_k | _TODO_ | _TODO_ |

**Reglas a respetar:**
- Mismo modelo de embeddings para indexar y consultar.
- La ingesta construye el índice; la consulta **solo lo lee**.
- Documentar casos concretos donde la léxica rescata lo que la vectorial pierde (y al revés): es la mejor evidencia de que la hibridación funciona.

---

## ✂️ Estrategias de chunking y comparación

> **Requisito:** al menos **20 chunks** con como mínimo una de las dos estrategias. Las estrategias deben diferenciarse de verdad (ej.: tamaño fijo con overlap vs. por encabezados).

### Estrategia A — _TODO_ (ej. tamaño fijo + overlap)
- Parámetros: tamaño = _TODO_, overlap = _TODO_
- Por qué: _TODO_
- Cantidad de chunks resultantes: _TODO_

### Estrategia B — _TODO_ (ej. por estructura de encabezados)
- Parámetros: límites = _TODO_ (ej. subdivisión si supera N tokens, repitiendo el encabezado)
- Por qué: _TODO_
- Cantidad de chunks resultantes: _TODO_

**Buenas prácticas:**
- Si un chunk pierde su encabezado al subdividirse, **repetirlo**: el chunk debe entenderse solo.
- Leer ~20 chunks a ojo antes de medir (cortes a mitad de lista, secciones sin encabezado, chunks demasiado cortos).

### 📊 Comparación (mismo dataset, mismo top_k = _TODO_)

| Métrica | Estrategia A | Estrategia B |
|---------|:------------:|:------------:|
| Precision@k | _TODO_ | _TODO_ |
| Recall@k | _TODO_ | _TODO_ |
| Hit rate@k | _TODO_ | _TODO_ |
| MRR | _TODO_ | _TODO_ |
| Nº de chunks | _TODO_ | _TODO_ |

**Decisión final:** _TODO — elegir una estrategia con los números, explicando trade-offs (una puede ganar en unas métricas y perder en otras)._

---

## 🧪 Golden dataset

Archivo: `evals/dataset.jsonl` — **≥25 preguntas**, construidas por mí y etiquetadas contra el corpus.

**Tipos de preguntas a cubrir:**

| Tipo | Ejemplo ilustrativo (no copiar) |
|------|--------------------------------|
| Directa | "¿Con cuánta anticipación tengo que pedir las vacaciones?" |
| Con sinónimos | "¿Cuánta plata me dan por mes para pagar internet en casa?" |
| Cruza documentos | "Si me roban la notebook durante un viaje de trabajo, ¿qué tengo que hacer y puedo pedir reintegro?" |
| Distractor cercano | "¿Cuántos días me corresponden por casamiento?" |
| Fuera de alcance (bonus) | "¿Nubbix tiene estacionamiento para empleados en la oficina?" |

**Formato sugerido de cada línea:**

```json
{"id": "q01", "question": "...", "type": "direct|synonym|cross_doc|distractor|out_of_scope", "expected_chunks": {"strategy_a": ["hr_policies.md_3"], "strategy_b": ["hr_policies.md_1"]}, "expected_answer": "..."}
```

⚠️ Los chunks esperados **dependen de la estrategia**: etiquetarlos para cada una, así la comparación usa la misma fórmula.

---

## 📈 Evaluación

`evals/runner.py` mide **por separado** y **para cada estrategia**:

### Retrieval
- **Precision@k** y **Recall@k** contra los chunks esperados.
- Complementarias: **Hit rate** y **MRR**.
- Ojo: si la mayoría de las preguntas tiene 1 chunk esperado y recupero 3, precision@3 tiene techo ≈ 0.33 aunque funcione bien → leer precision y recall juntas.

### Generación
- **Groundedness** con LLM-as-judge: ¿lo que responde el asistente se sostiene en los chunks que cita?

### Resultados

| Métrica | Estrategia A | Estrategia B |
|---------|:------------:|:------------:|
| Precision@k | _TODO_ | _TODO_ |
| Recall@k | _TODO_ | _TODO_ |
| Hit rate | _TODO_ | _TODO_ |
| MRR | _TODO_ | _TODO_ |
| Groundedness | _TODO_ | _TODO_ |
| Rechazo correcto (bonus) | _TODO_ | _TODO_ |

> ✅ Los números de esta tabla deben coincidir con lo que reporta el runner.

---

## 🙅 Rechazo honesto (bonus)

Cuando la respuesta no está en la base documental, el asistente lo dice en lugar de inventar.

- Respuesta de rechazo **explícita y consistente** (para medirla automáticamente): _TODO — ej. "No encontré esa información en la documentación oficial de Nubbix."_
- Preguntas fuera de alcance marcadas en `dataset.jsonl` (`type: out_of_scope`).
- Métrica de **rechazo correcto** reportada por el runner.
- Ejemplo documentado:

```json
// TODO: pegar salida real
```

---

## ⭐ Extra credits (opcional)

> Solo **después** de tener el flujo principal funcionando y medido. Documentar con su efecto medido.

- [ ] **Re-ranking con cross-encoder** → delta de métricas vs. sin re-ranking + costo en latencia.
- [ ] **Query rewriting / multi-query** para preguntas mal formuladas → efecto medido.
- [ ] **UI mínima** (Streamlit o similar) con citas navegables.

---

## ⚠️ Limitaciones conocidas

- _TODO_

---

## 🤖 Uso de IA en el desarrollo

> La consigna pide documentar los prompts usados y cómo influyeron en las decisiones técnicas. Si se usa IA para generar preguntas del golden dataset, **revisar y etiquetar cada una manualmente** contra el corpus.

- _TODO_

---

## ✅ Checklist de entrega

**Obligatorio**
- [ ] Claves de API por variable de entorno, nunca en el código.
- [ ] Ingesta corre de cero con **un solo comando por estrategia** y deja el índice persistido.
- [ ] Ambas estrategias implementadas, seleccionables por parámetro, en colecciones separadas.
- [ ] Al menos 20 chunks con una de las estrategias.
- [ ] Búsqueda híbrida (léxica + vectorial) con método de fusión documentado.
- [ ] Al menos una consulta que devuelva **JSON válido con citas a chunks reales**.
- [ ] Prompts de generación y juez en YAML.
- [ ] Golden dataset con ≥25 preguntas, incluyendo difíciles.
- [ ] Suite de evals corrida sobre **las dos estrategias**, resultados en este README.
- [ ] Comparación de chunking en tabla + decisión justificada.
- [ ] README y código consistentes: se puede instalar, indexar y consultar sin preguntar nada.
- [ ] `.gitignore` con índice persistido, `.env` y dependencias.
- [ ] Repo público en Git.

**Antes de entregar**
- [ ] Borrar el índice local y correr la ingesta desde cero (idealmente desde un clon nuevo).
- [ ] Verificar que el JSON sea consumible sin transformaciones.
- [ ] Confirmar que los números del README coinciden con el runner.
- [ ] Revisar que no haya credenciales expuestas.

---

## 🗺️ Hoja de ruta sugerida

1. **Leer** la consigna y los 3 documentos del corpus.
2. **Estructura** de carpetas + `.gitignore` + `.env.example`.
3. **Flujo mínimo**: 1 estrategia de chunking → búsqueda vectorial → respuesta con citas.
4. **Leer chunks a ojo** y ajustar.
5. **Golden dataset** (empezarlo temprano, en paralelo).
6. Sumar **búsqueda léxica** + **fusión híbrida**.
7. Implementar la **segunda estrategia** de chunking.
8. **Runner de evals** (retrieval + groundedness) sobre ambas estrategias.
9. **Decidir** estrategia con números y documentar.
10. Bonus: rechazo honesto. Luego, extra credits si hay tiempo.
11. Prueba final desde cero + revisión del README.

Commits chicos y descriptivos, ej.: `feat: agregar búsqueda híbrida con RRF`.

---

## 🚫 Errores comunes a evitar

- Saltar a extra credits antes de tener el flujo principal funcionando y medido.
- Dejar credenciales en el código.
- Re-indexar el corpus en cada consulta.
- Comparar estrategias con datasets, top_k o fórmulas distintas.
- Golden dataset solo con preguntas obvias que repiten palabras del documento.
- Evaluar solo la respuesta final sin separar retrieval y generación.
- Citar chunks que no sostienen lo que dice la respuesta.
- Re-rankear por defecto sin medir efecto ni latencia.
- No probar la ingesta desde cero antes de entregar.

---

## 🏅 Rúbrica de evaluación

Niveles Excelente / Satisfactorio / Insuficiente por categoría. **Aprobación: 70/100** · 81–100 supera lo esperado.

| Categoría | Qué se evalúa |
|-----------|---------------|
| Ingesta y reproducibilidad | Pipeline por comando de punta a punta, indexación en vector DB, búsqueda híbrida funcionando. |
| Estrategia de chunking | Comparación de dos estrategias contra el golden dataset y decisión con números. |
| Calidad del retrieval | Golden dataset (≥25, casos complejos/cruzados) y precision/recall separados de la generación. |
| Groundedness y respuestas | Contrato JSON con citas y LLM-as-judge de groundedness. |
| Código y README | Modularidad (`/src`, `/ingest`, `/evals`), README con setup, corpus, decisiones, números y conclusiones. |

> Bonus y extra credits no son requisito de aprobación; si se abordan, documentarlos con su efecto medido.
