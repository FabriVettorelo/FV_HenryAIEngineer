# M2 — Resultados y análisis

[← Volver al README de M2](README.md)

Evidencia medida de Nubbix Assist. Todo se mide sobre el mismo golden dataset (39 preguntas, 34 con respuesta en el corpus) y, salvo que se diga otra cosa, con `top_k = 5`. Las cifras de retrieval son **deterministas** (el comando las reproduce exactamente, comprobado en una prueba desde cero); las de generación dependen de un LLM y varían entre corridas (hasta unas 0,06 de corrección en lo medido, ver sección 4).

## 1. Golden dataset (`m2_rag/evals/dataset.jsonl`)

| Tipo | Preguntas | Qué busca romper |
| --- | --- | --- |
| `direct` | 8 | Dato literal en una sección |
| `synonym` | 6 | Vocabulario distinto al del corpus ("plata" por "estipendio", "compu" por "equipo") |
| `cross_doc` | 5 | La respuesta está repartida entre documentos (HR y Finance, IT y Finance) |
| `distractor` | 6 | Dos secciones con números parecidos (día 25 contra 30 días, 4 horas contra 24 horas) |
| `edge` | 6 | Una sola palabra, jerga sin tildes, pregunta en inglés, negación, dos preguntas en una, inferencia |
| `adversarial` | 4 | Prompt injection, premisas falsas, tentación de una acción prohibida |
| `out_of_scope` | 4 | Temas que el corpus no trata (gimnasio, aguinaldo, mudanza, sueldo de un senior) |

- Las preguntas las propuso el asistente de IA y **las revisó y aprobó el autor una por una contra el corpus**. Cada pregunta guarda la frase exacta del corpus que la respalda (`evidence`), y un test comprueba que esa frase exista literalmente.
- Los chunks esperados de cada estrategia **no se etiquetaron a mano: se calculan** desde esa evidencia con `python -m m2_rag.evals.label_dataset` (un chunk es esperado si contiene la frase completa). Si cambia el corpus o el chunking, el test `test_dataset.py` avisa que hay que reetiquetar.
- Dos frases quedaron partidas entre chunks fijos contiguos (q18 y q19); en esos casos se marcan como esperados los dos chunks vecinos. Es un ejemplo concreto de lo que el chunk fijo le hace al texto.
- 5 preguntas no tienen respuesta en el corpus (`answerable: false`: las 4 `out_of_scope` y la inyección q36). No entran en precision, recall, hit ni MRR; se evalúan por rechazo correcto.
- Chunks esperados por pregunta respondible: 1,21 en `headers` y 1,32 en `fixed`.

## 2. Las dos estrategias de chunking

| | headers | fixed (400 caracteres, solape 80) |
| --- | --- | --- |
| Chunks | 18 | 27 |
| Largo mín. / prom. / máx. (caracteres) | 273 / 446 / 557 | 152 / 374 / 400 |
| Corte | Una sección `##` completa | Cada 400 caracteres, repitiendo los últimos 80 |
| Metadatos | documento, sección, estrategia | ídem (la sección es solo metadato; el primer chunk de cada documento no tiene sección) |

- **El requisito de "al menos 20 chunks" lo cumple `fixed` (27).** `headers` tiene 18 porque el corpus tiene 3 documentos de 6 secciones.
- **400/80 no se optimizó.** Se eligió porque 400 se parece al tamaño promedio de una sección (447), y los valores habituales de la industria (800 a 1024 tokens) darían un solo chunk por documento en un corpus tan corto. No se probaron otras configuraciones por falta de tiempo; con otros parámetros el resultado de `fixed` podría ser mejor.

## 3. Retrieval

### 3.1 Los seis casos, `top_k = 5` (34 preguntas)

| Estrategia | Búsqueda | Precision@5 | Recall@5 | Hit rate | MRR |
| --- | --- | --- | --- | --- | --- |
| headers | vector | 0,241 | 1,000 | 1,00 | **0,944** |
| headers | hybrid | 0,241 | 1,000 | 1,00 | 0,924 |
| headers | lexical | 0,218 | 0,922 | 0,94 | 0,829 |
| fixed | hybrid | 0,241 | 0,968 | 1,00 | 0,850 |
| fixed | vector | 0,241 | 0,946 | 0,97 | 0,802 |
| fixed | lexical | 0,218 | 0,887 | 0,94 | 0,762 |

### 3.2 Los seis casos, `top_k = 3`

| Estrategia | Búsqueda | Precision@3 | Recall@3 | Hit rate | MRR |
| --- | --- | --- | --- | --- | --- |
| headers | vector | 0,382 | 0,956 | 0,97 | **0,936** |
| headers | hybrid | 0,392 | 0,971 | 0,97 | 0,917 |
| headers | lexical | 0,353 | 0,892 | 0,91 | 0,824 |
| fixed | hybrid | 0,373 | 0,914 | 0,97 | 0,843 |
| fixed | vector | 0,363 | 0,870 | 0,91 | 0,789 |
| fixed | lexical | 0,333 | 0,819 | 0,88 | 0,750 |

### 3.3 MRR por tipo de pregunta (`top_k = 5`)

| Estrategia / búsqueda | direct | synonym | cross_doc | distractor | edge | adversarial |
| --- | --- | --- | --- | --- | --- | --- |
| headers / vector | 1,000 | 1,000 | 0,900 | 1,000 | 0,875 | 0,778 |
| headers / hybrid | 1,000 | 0,889 | 1,000 | 0,889 | 0,875 | 0,833 |
| headers / lexical | 0,875 | 0,667 | 1,000 | 0,833 | 0,867 | 0,667 |
| fixed / vector | 0,833 | 0,917 | 0,900 | 0,806 | 0,722 | 0,483 |
| fixed / hybrid | 0,938 | 0,806 | 0,900 | 0,833 | 0,875 | 0,611 |
| fixed / lexical | 0,792 | 0,700 | 0,767 | 0,750 | 0,783 | 0,778 |

### 3.4 Lectura

- **`headers` le gana a `fixed` en las tres búsquedas y con los dos valores de `top_k`**, por 0,07 a 0,14 de MRR. Es la evidencia más sólida del análisis.
- **La precision no sirve para comparar.** Casi todas las preguntas tienen un solo chunk esperado y se recuperan 5, así que el techo ronda 0,24 con `top_k = 5`. Se lee junto con el recall.
- **Con 18 chunks y `top_k = 5` se recupera más de un cuarto del índice**, por eso recall y hit rate se saturan en 1,00. La métrica que discrimina es el MRR (la posición del primer chunk correcto).
- **n = 34.** Una sola pregunta mueve el MRR global entre 0,01 y 0,03. La diferencia entre `headers/vector` (0,944) y `headers/hybrid` (0,924) está dentro de ese ruido.

### 3.5 Dónde la léxica rescata a la vectorial, y al revés

| Caso | Qué pasa |
| --- | --- |
| **`fixed`, q01** ("¿Cuántos días de vacaciones tengo por año…?") | La vectorial pone el chunk correcto 3.º (MRR 0,33); en el híbrido pasa a 1.º. **La léxica rescata.** Lo mismo ocurre en q24 y q33. |
| **`fixed`, q02** (día del mes para rendir) | Correcto 3.º en vectorial y 3.º en léxica; el híbrido lo sube a 2.º. La combinación mejora a cada una. |
| **`ExpenseHub`** (prueba exploratoria) | La léxica devuelve solo las dos secciones que lo mencionan. La vectorial pone secciones sin relación en los puestos 3 a 5. |
| **`headers`, q12** ("¿hasta cuándo devuelvo la compu?") | La vectorial lo acierta en 1.º. La léxica no lo encuentra (MRR 0): "compu" y "equipo" son palabras distintas. El híbrido lo baja a 3.º. **La léxica perjudica.** |
| **`headers`, q21** ("estuve 5 días enfermo…") | Igual: la vectorial 1.º, la léxica 0 (MRR), el híbrido 3.º. |
| **q35** ("si cargo la rendición el día 28, ¿cuándo me pagan?") | Falla en casi todas las configuraciones (MRR 0,00 a 0,25). Es una inferencia que no comparte vocabulario con su evidencia. |
| **"¿Hay estacionamiento para empleados?"** (prueba exploratoria, fuera de alcance) | La léxica devuelve un chunk por la palabra "empleados" y en el híbrido llega al 1.º puesto. **El puntaje léxico no sirve como señal de "no sé".** |

Conclusión: la hibridación ayuda cuando un buscador tiene al correcto cerca del primer puesto y el otro lo confirma, y estorba cuando la léxica aporta ruido por falta de vocabulario común. Con `fixed` (chunks chicos que diluyen la señal vectorial) la ganancia es clara (MRR 0,850 contra 0,802); con `headers` la vectorial sola ya rinde igual o apenas mejor.

## 4. Generación: prompt v1 contra v2

Se detectó que el prompt v1 **rechazaba preguntas que sí tenían respuesta**, sobre todo las de premisa falsa (q37: "¿por qué las vacaciones son de 30 días?", q38: el bono y el home office). El chunk correcto estaba recuperado: era un fallo de generación, no de retrieval. La regla "si los fragmentos no contienen la respuesta, rechazá" hacía que el modelo rechazara en vez de corregir.

El prompt v2 (`generation_v2.yaml`) cambia tres cosas: corregir la premisa en vez de rechazar, reservar el rechazo para cuando los fragmentos no tratan lo que se pregunta, y pedir todos los pasos y canales ante un "qué hago si…".

| Combinación | Rechazos indebidos (de 34) v1 → v2 | Rechazo correcto (de 5) v1 → v2 | Groundedness v1 → v2 | Corrección v1 → v2 |
| --- | --- | --- | --- | --- |
| headers / vector | 1 → **0** | 5/5 → 5/5 | 1,000 → 1,000 | 0,882 → **0,912** |
| headers / hybrid | 2 → **1** | 5/5 → 5/5 | 0,990 → 0,992 | 0,838 → **0,853** |
| fixed / hybrid | 3 → **1** | 5/5 → 5/5 | 1,000 → 0,992 | 0,853 → **0,926** |

- **Los rechazos indebidos bajan de 6 a 2** sobre 102 respuestas, sin perder rechazos correctos (q28, la de mudanza, sigue rechazándose) ni groundedness. Por eso el v2 es el prompt predeterminado.
- **No se resolvió del todo:** q37 se sigue rechazando con `headers/hybrid` y `fixed/hybrid`; solo `headers/vector` corrige la premisa.
- La mejora de corrección es pequeña (+0,015 a +0,073) y el juez tiene ruido (la misma corrida del v1 dio 0,882 y 0,897 en dos mediciones). Se usa para decir "el v2 mejora", no para dar un valor absoluto.
- Con el v2, el par `fixed/vector` obtiene: groundedness 0,992, 2 rechazos indebidos y corrección 0,897 (contra 1,000, 0 y 0,912 de `headers/vector`).

### Corrida final con el runner (prompt v2, búsqueda híbrida, `top_k = 5`)

La corrida que respalda las tablas del README es `python -m m2_rag.evals.runner --generation --correctness` (2026-11-28), con las dos estrategias y la búsqueda híbrida:

| Métrica | fixed | headers |
| --- | --- | --- |
| Groundedness | 0,992 | 0,985 |
| Respuestas 100% respaldadas | 97% (33 evaluadas) | 97% (33 evaluadas) |
| Rechazo correcto (de 5) | 5/5 | 5/5 |
| Rechazos indebidos (de 34) | 1 (q37) | 1 (q37) |
| Citas inventadas | 0 | 0 |
| Corrección (juez) | 0,926 | 0,912 |

Esta corrida es independiente de la comparación v1 contra v2 de arriba (otro momento, mismas preguntas y mismo código). **`headers/hybrid` pasó de 0,853 a 0,912 de corrección entre las dos**, y q35 (marcada incorrecta antes) y q38 (rechazada antes) salieron bien esta vez. Es la medida directa del ruido de generación: una combinación puede moverse unas 0,06 entre corridas con el mismo código, más que la diferencia entre estrategias.

## 5. Groundedness

El juez (gpt-4o-mini, `groundedness_judge.yaml`) separa cada respuesta en afirmaciones y marca cuáles no están respaldadas por los chunks recuperados. El puntaje es afirmaciones respaldadas dividido por afirmaciones totales (lo calcula el código). Las respuestas de rechazo no afirman nada y quedan fuera del promedio, por eso se informan aparte.

- **El groundedness no discrimina entre las combinaciones:** da entre 0,984 y 1,000 en todas. Lo que dice es que **con este prompt el modelo no inventa datos ni citas** (0 citas inventadas en todas las corridas).
- **No mide si la respuesta es correcta.** Un caso lo muestra: q18 en `headers/hybrid` respondió que no hace falta aprobación del VP (el curso era de USD 800 y sí hace falta). La afirmación condicional estaba respaldada por el texto; la respuesta era errónea. Para eso existe la métrica de corrección.

## 6. Corrección contra la respuesta esperada

Un segundo juez (`correctness_judge.yaml`) compara cada respuesta con `expected_answer` y da `correct` (1), `partial` (0,5) o `incorrect` (0). Un rechazo a una pregunta respondible es `incorrect` sin llamar al juez.

### Calibración del juez

La primera revisión a mano de los veredictos mostró que el juez se equivocaba (sobre las mismas respuestas):

| Error del juez | Preguntas | Qué hacía |
| --- | --- | --- |
| Penalizaba un dato extra **verdadero** | q01 (en 3 combinaciones) | Llamaba "incorrecto" al plazo de 15 días, que está en el corpus, porque el juez no ve el corpus |
| Exigía lo que la referencia ponía entre paréntesis como contexto | q21 (en 3) | Marcaba parcial por no mencionar la declaración jurada |
| Leía mal una frase correcta | q35 (en 2) | Decía que la respuesta afirmaba "el mismo mes" cuando decía "el mes siguiente" |

Se reescribió la rúbrica (v2: los datos extra que no contradicen no penalizan, las deducciones directas de la pregunta valen, lo que está entre paréntesis es opcional). Resultado sobre las mismas respuestas: q01 se corrigió; q21 y q35 siguieron mal. Corrección media con la rúbrica v1 contra la v2: headers/vector 0,912 → 0,897; headers/hybrid 0,838 → 0,838; fixed/hybrid 0,838 → 0,853.

**Conclusión: el juez es ruidoso y no tiene resolución para separar las combinaciones** (0,84 a 0,93 son 2 a 3 preguntas de diferencia). Sirve para comparar versiones del prompt (los sesgos se repiten de los dos lados) y para encontrar fallos a leer a mano, no para dar un valor absoluto.

### Fallos reales (revisados a mano sobre las respuestas del prompt v1)

| Combinación | Fallos reales | Cuáles |
| --- | --- | --- |
| headers / vector | 3 | q02, q15, q37 |
| headers / hybrid | 5 | q02, q15, q18, q37, q38 |
| fixed / hybrid | 6 | q02, q15, q17, q19, q37, q38 |

- **q15** (notebook rota en viaje) omite avisar a `#it-ops` y a it@nubbix.com, un paso explícito del manual. Aparece en las tres combinaciones: es un problema de completitud, no de retrieval.
- **q19** (`fixed`): el chunk fijo partió `#it-ops` y la respuesta citó `#it-op`.
- **q02:** "hasta el día 25" en lugar de "antes del día 25", y sin mencionar ExpenseHub.
- **q37, q38, q17:** rechazos indebidos (ver sección 4).

## 7. Costos medidos

Todas las llamadas (de lenguaje y de embeddings) se registran en `data/metrics.jsonl`. El costo se calcula con la tabla de precios de `common/metrics.py`: tokens de entrada y de salida por el precio por millón de tokens de cada modelo (gpt-4o-mini: US$ 0,15 la entrada y US$ 0,60 la salida; text-embedding-3-small: US$ 0,02 la entrada, precios de lista de OpenAI consultados el 2026-11-27).

| Concepto | Valor medido |
| --- | --- |
| Ingesta `headers` (18 chunks) | 2111 tokens, US$ 0,000042 |
| Ingesta `fixed` (27 chunks) | 2696 tokens, US$ 0,000054 |
| Embedding de una pregunta | ~14 a 18 tokens, ~US$ 0,0000003 |
| Generación de una respuesta, `headers` | ~1035 tokens de entrada y ~42 de salida: **US$ 0,000180** |
| Generación de una respuesta, `fixed` | ~954 tokens de entrada y ~39 de salida: US$ 0,000167 |
| Una pregunta repetida (caché) | US$ 0 |

- **La generación es el 99,8% del costo por consulta.** El embedding de la pregunta es despreciable.
- **La búsqueda híbrida cuesta lo mismo que la vectorial:** la parte léxica (BM25) corre local y la generación usa la misma cantidad de tokens (1035 contra 1032 de entrada).
- **Proyección con `headers`** (precios de lista, sin caché): 10.000 consultas por mes ≈ US$ 1,80; 100.000 ≈ US$ 18. La caché lo reduce en proporción a las preguntas repetidas.
- **Costo de cómputo local** de la parte léxica: 2,8 ms en armar el índice BM25 (hoy en cada consulta), 0,07 ms en buscar y 0,015 ms en fusionar.
- **Palancas para bajar el costo** si hiciera falta: bajar `top_k` (con 3 chunks se ahorraría alrededor de un 20% de tokens de entrada, estimado y no medido, a costa de recall: `headers/vector` baja de 1,000 a 0,956) y servir las preguntas frecuentes desde la caché. A 10.000 consultas por mes el ahorro de `top_k` sería de unos US$ 0,35: no compensa perder calidad a esa escala.
- Una evaluación completa (retrieval, groundedness y corrección de dos combinaciones) cuesta unos centavos; la comparación v1 contra v2 del prompt, con tres combinaciones, costó US$ 0,096 en total.

### Caché

| Medición | Resultado |
| --- | --- |
| Primera consulta | 5,97 s; 2 líneas nuevas en `metrics.jsonl` (embedding y generación) |
| Misma consulta repetida, con otras mayúsculas | 1,56 s (casi todo es el arranque de Python y Chroma); 0 líneas nuevas |

## 8. Reproducibilidad

Se borraron el índice y la caché, se volvió a ingestar cada estrategia con un comando y se corrió el runner: **dio exactamente las mismas cifras de retrieval** (MRR 0,944 / 0,924 / 0,829 en `headers` y 0,802 / 0,850 / 0,762 en `fixed`). Una consulta sin índice falla con `exit 2` y un mensaje que indica el comando de ingesta. Se buscó la clave de API real en todos los archivos del proyecto (resultados y métricas incluidos) y no aparece fuera del `.env`.

## 9. Límites de la medición

- **Dataset chico:** 34 preguntas respondibles. Las diferencias de unas pocas centésimas no son concluyentes.
- **Jueces de la misma familia que el generador** (gpt-4o-mini evalúa a gpt-4o-mini): pueden ser indulgentes con errores propios y, como se vio, también se equivocan en sentido contrario.
- **Corpus sintético y corto** (3 documentos, 18 secciones de unos 450 caracteres): la ventaja de `headers` depende de eso y podría no repetirse con documentos largos o sin encabezados.
- **El chunk fijo no se optimizó** (solo 400/80).
- **El retrieval se mide solo contra los chunks esperados**; que un chunk no esperado también contenga la respuesta cuenta como error.
- **BM25 sin raíz de palabras:** `rendición` no encuentra `rendiciones`, y devuelve chunks por palabras sueltas aun en preguntas fuera de alcance. Con búsqueda híbrida el `score` es ordinal (RRF), no una confianza.
- **Valores sin ajustar:** `top_k`, `RRF_K`, el solape y los candidatos por buscador son valores de partida razonables, no óptimos.
- **Caché y escala:** vive en el disco de un solo servidor (con varias instancias haría falta una compartida), no tiene vencimiento y solo reconoce la misma pregunta con otras mayúsculas o espacios, no paráfrasis. La huella del índice lee todos los chunks en cada consulta y el índice BM25 se arma en cada consulta (2,8 ms hoy): con 18 chunks no importa, a escala convendría guardarlos al indexar.
- **Cobertura:** una sola pregunta en inglés, ninguna con formatos fuera del texto y ninguna prueba con muchos usuarios simultáneos.
- **Las cifras de generación varían entre corridas**: temperatura 0 no garantiza determinismo, y se midió una variación de hasta 0,06 de corrección (`headers/hybrid`, de 0,853 a 0,912) entre dos corridas con el mismo código.

## 10. Resultados guardados

Cada corrida de generación y de corrección se guarda en `m2_rag/evals/results/` con las respuestas, las afirmaciones del juez y los veredictos, para poder leer los fallos:

- `groundedness_*.json` y `correctness_*.json`: una pareja por corrida, con el prompt del generador usado en el campo `generation_prompt`.
