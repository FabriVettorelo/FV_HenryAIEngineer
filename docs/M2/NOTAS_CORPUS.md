# Notas de lectura del corpus (M2, paso 1)

Lectura de los 3 documentos de `m2_rag/data/corpus/` (3 × 6 secciones = 18) para anticipar dificultades de chunking y de búsqueda, y para armar después el golden dataset. Las hipótesis de qué buscador falla en cada caso **no están medidas todavía**: se comprueban con el runner.

## Qué falla en cada buscador (hipótesis)

| Caso | Quién falla | Por qué |
| --- | --- | --- |
| Palabras distintas para lo mismo ("plata para el internet" contra "estipendio… conectividad") | Búsqueda léxica | Compara palabras literales y no encuentra coincidencias |
| Números o palabras parecidas que se confunden (90 días, 48 horas, "bono") | Búsqueda vectorial | El embedding resume el tema pero distingue mal los valores exactos |

## Secciones y datos exactos

### `hr_policies.md`

| # | Sección | Datos exactos |
| --- | --- | --- |
| 1 | Licencias y Vacaciones | 14 días corridos de vacaciones (más de 6 meses), pedido con 15 días de anticipación. Nacimiento 15 corridos, matrimonio 10 corridos, fallecimiento 3 hábiles, estudio hasta 10 al año (máx. 2 por examen) |
| 2 | Home Office | Mínimo 2 días presenciales por mes, estipendio de $45.000 ARS, aprobación si se trabaja fuera del país más de 14 días consecutivos |
| 3 | Enfermedad y Ausentismo | Avisar antes de las 10 AM por `#people-avisos`. Hasta 3 días: declaración jurada. 4 o más: certificado médico dentro de las 48 horas |
| 4 | Cumpleaños y Reconocimientos | Medio día libre, bono de $20.000 ARS, aniversarios de 1, 3 y 5 años en `#nubbix-family` |
| 5 | Feriados y No Laborables | Feriado en día de home office: no se recupera. Feriados puente: aprobación con 5 días de anticipación |
| 6 | Beneficios | Prepaga 100% empleado y 50% grupo familiar. Crédito de capacitación USD 500 anuales (la rendición va con Finance) |

### `it_manual.md`

| # | Sección | Datos exactos |
| --- | --- | --- |
| 1 | Accesos y Permisos | GitHub, AWS, VPN, GCP, Jira por ticket. Lectura: 4 horas hábiles. Admin o Producción: Tech Lead y CISO |
| 2 | Equipos y Hardware | MacBook M2/M3 o Dell XPS de 32 GB, renovación cada 3 años. Pérdida o robo: `#it-ops` e it@nubbix.com, denuncia policial en 48 horas (robo fuera del domicilio) |
| 3 | Contraseñas y MFA | Google Authenticator o 1Password, contraseñas que expiran a los 90 días con mínimo de 16 caracteres, prohibido compartir credenciales por Slack o mail |
| 4 | Seguridad de Datos y Backups | Datos sensibles solo en Google Drive o buckets de AWS, backups cada 6 horas con retención de 90 días, VPN obligatoria en Wi-Fi pública |
| 5 | Soporte y Mesa de Ayuda | `#it-help` o ticket. SLA: 2 horas hábiles (críticos) y 24 horas hábiles (generales). En un viaje: equipo de reemplazo y reintegro con Finance |
| 6 | Offboarding | Accesos desactivados en 24 horas, devolver el equipo antes del último día hábil, rotar credenciales y tokens |

### `finance_processes.md`

| # | Sección | Datos exactos |
| --- | --- | --- |
| 1 | Reintegro de Gastos y Viáticos | Facturas A o B a nombre de Nubbix S.A., tope de $25.000 ARS diarios para almuerzo o cena en viajes, rendición en ExpenseHub antes del día 25 |
| 2 | Compras de Insumos y Licencias | Menos de USD 200: Manager. USD 200 a 2000: Manager y VP. Más de USD 2000: 2 presupuestos y CFO |
| 3 | Cobro de Haberes | Pago el último día hábil del mes por transferencia, recibo digital el primer día hábil del mes siguiente |
| 4 | Capacitación y Reembolsos Educativos | USD 500 anuales, rendición en ExpenseHub dentro de 30 días de la compra, sin aprobación del VP si no supera el crédito |
| 5 | Bonos y Compensación Variable | Semestrales, liquidados con el sueldo de junio y diciembre, aumentos por mérito una vez al año |
| 6 | Facturación y Comprobantes | CUIT, condición frente al IVA y detalle. Archivo de 10 años en el Drive de Finance. Reintegro rechazable ante inconsistencias |

## Preguntas que cruzan documentos

| Pregunta | Secciones necesarias |
| --- | --- |
| Robo de la notebook en un viaje: qué hacer y si hay reintegro | IT-2, IT-5 y Finance-1 |
| Cómo usar el crédito de capacitación | HR-6 y Finance-4 |
| Cuándo se cobra el estipendio de home office | HR-2 y Finance-3 |

## Pares que se confunden (distractores)

| Dato | Aparece en | Tipo |
| --- | --- | --- |
| 90 días | Contraseñas (IT-3) y backups (IT-4) | Número repetido |
| 48 horas | Denuncia policial (IT-2) y certificado médico (HR-3) | Número repetido |
| 24 horas | SLA de consultas generales (IT-5) y offboarding (IT-6) | Número repetido |
| 14 días | Vacaciones (HR-1) y trabajo remoto en el exterior (HR-2) | Número repetido |
| "bono" | Cumpleaños (HR-4) y desempeño (Finance-5) | Misma palabra, cosas distintas |
| Día 25 y 30 días | Reintegro (Finance-1) y capacitación (Finance-4), ambos por ExpenseHub | Posible conflicto de plazos |

## Términos exactos (ayuda de la búsqueda léxica)

`#people-avisos`, `#nubbix-family`, `#it-ops`, `#it-help`, `ExpenseHub`, `CISO`, `CFO`, `VP`, `Jira`, `1Password`, `CUIT`, "10 AM", "USD 500".

## Preguntas con sinónimos (la léxica sola falla)

- "¿Cuánta plata me dan por mes para pagar internet en casa?" → HR-2 ("estipendio", "conectividad").
- "¿Cuántos días me corresponden por casamiento?" → HR-1 ("matrimonio").
- "¿Quién autoriza que entre al servidor de producción?" → IT-1 ("permisos de Administrador o Producción", "doble aprobación").

## Candidatas fuera de alcance (`out_of_scope`)

El corpus no dice nada sobre estos temas:

- Estacionamiento para empleados en la oficina.
- Aguinaldo o sueldo anual complementario.
- Días de vacaciones adicionales por antigüedad.
- Política de mascotas en la oficina.
- Licencia por mudanza.
- Seguro de vida o seguro médico del exterior.

Ojo: las preguntas fuera de alcance deben ser plausibles (que un empleado las haría de verdad) y verificarse una a una contra el corpus antes de etiquetarlas.

## Para tener en cuenta en el chunking

- Las secciones miden entre 274 y 559 caracteres (promedio 447, medido con un script): caben enteras en un chunk, por lo que el chunking por encabezados da 18 chunks (menos de los 20 mínimos que pide la consigna).
- Hay listas (licencias especiales, condiciones de reintegro, pasos ante robo) que un corte por tamaño fijo puede partir a la mitad.
- Si una sección se subdivide, cada parte debe repetir el encabezado: el título es lo que le dice al chunk de qué trata.
