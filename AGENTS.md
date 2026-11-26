# Instrucciones para trabajar en el proyecto (M1, M2…)

## Contexto y objetivo

Proyecto Integrador de AI Engineering de Henry, que crece por módulos sobre la misma base (Nubbix, soporte al cliente). **M1** (entregado, tag `m1-entrega`): CLI que clasifica consultas, propone respuestas y sugiere acciones para un agente humano. **M2** (en curso): embeddings y búsqueda por coseno sobre políticas de la empresa en una base de datos. M3 y M4 vendrán después.

## Organización de la documentación

- `README.md` (raíz) es solo el índice: tabla de módulos, instalación, `.env` y tests comunes.
- Cada módulo tiene `docs/Mx/README.md` (uso y decisiones) y `docs/Mx/RESULTADOS.md` (evidencia medida). Los enlaces a la consigna de cada módulo van en su README.
- Al terminar un módulo se marca con un tag (`mx-entrega`). No reescribir la documentación de un módulo entregado salvo para corregir errores.
- **Cada módulo es una carpeta autocontenida con su número:** `m1_triage/`, `m2_rag/`, `m3_…/`, con su propio código, `prompts/`, `evals/` y `tests/`. Lo que usan varios módulos vive en `common/` (clientes de LLM, métricas, logger, `LLMResponse`) y `common/` nunca importa de un módulo.
- Las consignas piden rutas como `src/`, `evals/runner.py` o `prompts/`: se interpretan **dentro de la carpeta del módulo** (por ejemplo `m1_triage/evals/runner.py`). Los comandos se ejecutan desde la raíz: `python -m m1_triage.main`, `python -m m1_triage.evals.runner`.
- El código nuevo no debe romper los tests de módulos anteriores: sirven como red de seguridad (`pytest` corre todos).

## Forma de colaborar

- La interacción con el estudiante es **human in the loop**: el asistente propone y explica; el usuario revisa, da feedback y conserva la decisión sobre los cambios y los próximos pasos. Avanzar con su participación y respetar el alcance que autorice.
- Responder en español, explicar con ejemplos concretos y avanzar en pasos pequeños. Cuando ayude, relacionar Python con JavaScript.
- Priorizar la comprensión del estudiante: ante consultas de aprendizaje, explicar y orientar antes de reescribir su código. Implementar cuando lo pida explícitamente.
- Mantener funciones pequeñas y responsabilidades claras; evitar frameworks propios y abstracciones innecesarias.
- Distinguir requisitos oficiales, recomendaciones y decisiones locales. No inventar resultados, implementaciones ni exigencias de la consigna.
- Mantener el README sincronizado con el comportamiento real. Documentar el uso de IA, los prompts de asistencia relevantes y su influencia en las decisiones.

## Contrato y requisitos de M1 que se deben preservar

- CLI en `m1_triage/main.py` (la consigna dice `src/main.py` o equivalente); salida JSON validada con `answer`, `confidence`, `category`, `actions`.
- `category` admite únicamente `billing`, `technical`, `account`, `other`; `actions` es una lista de sugerencias para una persona, no acciones ejecutadas.
- Validar con Pydantic y definir reintentos acotados ante parsing/validación inválidos. Manejar errores transitorios y rate limits explícitamente.
- Al menos dos proveedores LLM configurables mediante una abstracción mínima, sin cambiar la lógica de negocio al alternarlos. (Deberia priorizar OPENAI y de fallback otro modelo, tambien fijarse de balancear las cargas y latencias)
- Al menos dos versiones de prompt en `m1_triage/prompts/*.yaml`, fuera del código, comparadas sobre el mismo dataset. Justificar la técnica elegida con resultados.
- Dataset propio de al menos 30 casos etiquetados en `m1_triage/evals/dataset.jsonl`, con cobertura de las cuatro categorías y entradas variadas/ambiguas.
- Runner de evals como script simple en `m1_triage/evals/runner.py`, ejecutable por comando, con score global y por categoría. No convertirlo en una suite de pytest ni en un framework de evals.
- Guardrail de entrada y guardrail de salida; contemplar moderación e intentos de prompt injection.
- Métricas append-only por request en `data/metrics.jsonl`: timestamp, tokens de prompt/completion/total, latencia en segundos y costo estimado en USD. Documentar cómo se calcula el costo.
- Usar JSONL para métricas; la guía indica no usar SQLite ni otra base de datos para este propósito.

## Seguridad y configuración

- Claves mediante variables de entorno; `.env.example` contiene solo nombres y valores ficticios.
- Nunca incluir secretos en código, documentación, ejemplos, logs o commits. No versionar `.env`, `.venv/` ni dependencias instaladas.
- Tratar el texto del ticket como entrada no confiable, separado de las instrucciones del sistema.
- No ejecutar acciones sugeridas por el modelo ni prometer operaciones reales de cuenta/facturación que el servicio no realiza.
- Documentar proveedor, modelo, temperature, límites de tokens y precios utilizados. No inventar precios ni mediciones.

## Desarrollo y verificación

1. Completar primero el flujo mínimo: consulta → proveedor → validación → JSON → métricas.
2. Agregar segundo proveedor, prompts alternativos, guardrails y evals.
3. Comparar resultados y documentar decisiones antes de sumar extras.
4. Verificar casos válidos, ambiguos, maliciosos, errores de API y agotamiento de reintentos según lo implementado.
5. Antes de entregar, ejecutar CLI y evals realmente, verificar una línea de métricas y comprobar instalación limpia. Informar límites o comprobaciones pendientes.

Los comandos de la CLI y de los evals están definidos (ver `docs/M1/README.md`). Antes de documentar un comando nuevo o cambiado, verificarlo contra la implementación. No consumir APIs pagas para una verificación sin que el usuario haya autorizado ese uso; los tests (`pytest`) no llaman a ninguna API.

## Estado actual del proyecto

### M2 (en curso)

**Nubbix Assist**: RAG sobre la documentación interna (HR, IT, Finance) con citas. La consigna y el checklist están en `docs/M2/CONSIGNA.md` (documento de trabajo: marcar las casillas a medida que se avanza). Al final, `docs/M2/README.md` será el documento definitivo para quien revise (qué se hizo y cómo ejecutarlo), con los números reales del runner.

Requisitos clave: ingesta por comando y por estrategia (índice persistente, una colección por estrategia), 2 estrategias de chunking comparadas con métricas, búsqueda híbrida (léxica + vectorial) con fusión documentada, salida JSON `{user_question, system_answer, chunks_related}`, golden dataset ≥25, evals separados de retrieval y groundedness (LLM-as-judge) y prompts en YAML. Sin implementar todavía.

### M1 (entregado, 06/11/2026)

Implementado y documentado:

- **CLI** en `m1_triage/main.py` (`python -m m1_triage.main`): OpenAI como proveedor principal (`gpt-4o-mini`) y Gemini como fallback (`gemini-3.5-flash-lite`); `--provider` fija uno sin fallback. Salida validada con Pydantic (`m1_triage/schemas.py`), reintentos acotados y manejo explícito de 429/5xx. Anthropic no se usa.
- **Prompts** en `m1_triage/prompts/`: `system-prompt-v1.yaml` (zero-shot, el elegido) y `system-prompt-v2.yaml` (few-shot, comparado y descartado). El ticket viaja separado de las instrucciones, entre `<consulta_del_cliente>`.
- **Guardrails** en `m1_triage/guardrails.py`: detector de prompt injection, moderación de OpenAI, validación de entrada y chequeo de salida.
- **Métricas** en `common/metrics.py` → `data/metrics.jsonl` (una línea por llamada al modelo). **Logging** estructurado sin PII en `common/logger.py` (`--verbose`; el contenido del ticket solo con `--log-contenido`, redactado). Clientes de OpenAI y Gemini en `common/clients/`.
- **Evals** en `m1_triage/evals/`: `dataset.jsonl` (52 casos, splits `dev` y `holdout`), `adversarial.jsonl` (12 ataques) y `runner.py`.
- **Tests** en `m1_triage/tests/` (pytest, sin API); los 2 de integración, que sí llaman a las APIs, se excluyen por defecto (`pytest -m integration`).
- **Documentación**: `docs/M1/README.md` describe comandos, resultados medidos, decisiones y limitaciones. `docs/M1/RESULTADOS.md` guarda la evidencia detallada (comparaciones, adversarial, limitaciones). El `README.md` raíz es el índice con la instalación común. Mantenerlos sincronizados con cualquier cambio.
- Hecho como extra credit: comparativa de modelos (OpenAI contra Gemini).
