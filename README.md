# Nubbix AI — Proyecto Integrador de AI Engineering (Henry)

Proyecto que crece por módulos sobre una misma base: un asistente de soporte para **Nubbix**, un SaaS para pymes de LATAM (≈12.000 clientes, ≈400 tickets diarios). Las respuestas son borradores para una persona: el sistema nunca ejecuta acciones.

## Módulos

| Módulo | Qué agrega | Documentación | Estado |
| --- | --- | --- | --- |
| **M1** | Triage de tickets con LLMs: clasificación, respuesta propuesta, validación con Pydantic, fallback OpenAI → Gemini, evals, guardrails y métricas | [docs/M1/](docs/M1/README.md) · [Resultados](docs/M1/RESULTADOS.md) | Entregado (tag `m1-entrega`) |
| **M2** | **Nubbix Assist**, asistente RAG sobre la documentación interna (HR, IT y Finance): embeddings, Chroma, búsqueda híbrida (vectorial + BM25 con RRF), respuestas con citas, evals de retrieval y groundedness, caché | [docs/M2/](docs/M2/README.md) · [Resultados](docs/M2/RESULTADOS.md) · [Consigna](docs/M2/CONSIGNA.md) | Entregado (tag `m2-entrega`) |
| M3 | Por definir | | Pendiente |
| M4 | Por definir | | Pendiente |

Cada módulo tiene su carpeta en `docs/` con un `README.md` (qué hace, cómo se usa, decisiones) y un `RESULTADOS.md` (evidencia medida). Este README solo tiene lo común a todos.

## Estructura del repositorio

```text
├── m1_triage/             # M1: CLI de triage de tickets (código, prompts, evals y tests juntos)
├── m2_rag/                # M2: asistente RAG (código, prompts, evals y tests juntos; el índice y la caché se generan localmente)
├── common/                # código compartido entre módulos (clientes de LLM, métricas, logger)
├── data/metrics.jsonl     # métricas de llamadas al modelo, compartidas (append-only)
├── docs/
│   ├── M1/                # README.md y RESULTADOS.md de M1
│   └── M2/                # README.md y RESULTADOS.md de M2 (y la consigna de trabajo); uno por módulo
├── AGENTS.md              # instrucciones para el asistente de IA
├── .env.example           # variables de entorno, sin claves reales
└── requirements.txt
```

## Instalación

Probado con Python 3.12 (instalación limpia y tests). El código usa sintaxis de Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows (PowerShell): .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Completar `.env` con las claves reales (nunca se suben a Git):

| Variable | Obligatoria | Uso |
| --- | --- | --- |
| `OPENAI_API_KEY` | Sí | Proveedor principal y moderación. La clave necesita los permisos *Chat completions* y *Moderations*. |
| `GOOGLE_API_KEY` | Para el fallback | Gemini. |
| `GEMINI_MODEL` | No | Modelo de Gemini; por defecto `gemini-3.5-flash-lite`. |
| `EMBEDDING_MODEL` | M2 | Modelo de embeddings (el mismo para indexar y consultar); por defecto `text-embedding-3-small`. La clave de OpenAI también necesita el permiso *Embeddings*. |
| `CHROMA_PERSIST_DIR` | M2 | Carpeta del índice de Chroma (`./m2_rag/chroma_db`). |
| `TOP_K` | M2 | Chunks que se recuperan por consulta (5 por defecto). |
| `CACHE_ENABLED` | No | `false` apaga la caché de M2 (activa por defecto). |
| `CACHE_DIR` | No | Carpeta de la caché de M2 (`./m2_rag/cache`). |

## Tests

```bash
pytest                       # todos los módulos, sin API ni costo
pytest m1_triage             # solo un módulo (también: pytest m2_rag)
pytest -m integration        # llaman a las APIs reales (unos pocos tokens)
```

## Versiones entregadas

Cada módulo entregado queda marcado con un tag de Git para poder reproducirlo tal como se entregó:

```bash
git checkout m1-entrega      # estado del repositorio en la entrega de M1
git checkout m2-entrega      # estado del repositorio en la entrega de M2
git checkout main            # volver a la última versión
```

## Uso de IA en el desarrollo

El proyecto se construye con **Claude (Claude Code)** como asistente, en pasos pequeños y con revisión humana: la IA propone y escribe código, y yo ejecuto, reviso los resultados y decido. El detalle por módulo está en su README (M1: [Uso de IA](docs/M1/README.md#uso-de-ia-en-el-desarrollo); M2: [Uso de IA](docs/M2/README.md#uso-de-ia-en-el-desarrollo)).
