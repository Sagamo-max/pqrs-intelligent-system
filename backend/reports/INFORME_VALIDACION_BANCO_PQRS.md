# Informe de Validación — Banco de Pruebas Sintético SmartPQRS (120 Solicitudes)

## 1. Metadatos de Ejecución y Trazabilidad en PostgreSQL

- **Fecha y hora (UTC):** `2026-11-30T22:34:28.620989+00:00`
- **Commit evaluado:** `2934a67` (rama `deploy/heroku-container`)
- **Proveedor / Modelo IA:** `openai` / `gpt-6-luna`
- **Motor de sanitización:** Presidio + spaCy `es_core_news_md` (`_PRESIDIO_AVAILABLE=True`)
- **Total de solicitudes evaluadas:** `120` (`89` claras, `31` ambiguas)
- **Distribución por fuente (`ai_audits.classification_source`):** `{'openai': 120}`
- **Conteo de tipos crudos devueltos por el LLM (`suggested_type`):** `{'PETITION': 8, 'INFORMATION_REQUEST': 21, 'CLAIM': 30, 'COMPLAINT': 31, 'SUGGESTION': 30}`

### Persistencia Real Verificada en PostgreSQL

| Tabla | Filas del Benchmark (`BENCH-%`) | Total en Base de Datos |
|---|---:|---:|
| `claimants` | **120** | 126 |
| `tickets` (PQRS radicadas) | **120** | 131 |
| `ai_audits` | **120** | 131 |

> **Nota metodológica sobre subtipos Ley 1755:** El esquema del backend distingue `INFORMATION_REQUEST` y `CONSULTATION` como subtipos legales de `PETITION`. Para la matriz 4×4 y el F1 macro de las 4 categorías del banco (`PETITION`, `COMPLAINT`, `CLAIM`, `SUGGESTION`), ambos subtipos se homologan a `PETITION`; también se reporta el accuracy estricto por enum literal.

## 2. Resumen de Cumplimiento frente al Plan de Trabajo

| Criterio de Aceptación | Meta del Plan | Resultado Obtenido | Estado |
|---|---|---|---|
| F1-score macro promedio (4 categorías) | `>= 0.80` | **`0.9833`** (`98.33%`) | **CUMPLE** |
| Latencia promedio LLM (`ai_audits.latency_ms`) | `< 6.0 s` | **`2.252 s`** (`2251.7 ms`) | **CUMPLE** |
| Tasa de fuga de PII (Ley 1581 — 120 PQRS + 20 con PII) | `0.0%` | **`0.00%`** (120) / **`0.00%`** (20 con PII) | **CUMPLE** |

### Indicadores Complementarios de Exactitud

| Métrica | Resultado | Detalle |
|---|---|---|
| **Accuracy global (4 categorías homologadas)** | **`98.33%`** | 118 / 120 |
| **Accuracy estricto (enum literal sin homologar)** | **`80.83%`** | 97 / 120 |
| **Accuracy en casos claros** | **`97.75%`** | 87 / 89 |
| **Accuracy en casos ambiguos (~25%)** | **`100.00%`** | 31 / 31 |
| **Precisión en prioridad** | **`70.83%`** | 85 / 120 |
| **Precisión en área/dependencia** | **`88.33%`** | 106 / 120 |

## 3. Desempeño por Categoría PQRS

| Categoría | Soporte | TP | FP | FN | Precisión | Exhaustividad (Recall) | F1-score |
|---|---:|---:|---:|---:|---:|---:|---:|
| `PETITION` | 30 | 29 | 0 | 1 | 1.0000 | 0.9667 | **0.9831** |
| `COMPLAINT` | 30 | 30 | 1 | 0 | 0.9677 | 1.0000 | **0.9836** |
| `CLAIM` | 30 | 29 | 1 | 1 | 0.9667 | 0.9667 | **0.9667** |
| `SUGGESTION` | 30 | 30 | 0 | 0 | 1.0000 | 1.0000 | **1.0000** |
| **PROMEDIO MACRO** | **120** | — | — | — | **0.9836** | **0.9833** | **0.9833** |

## 4. Matriz de Confusión (4×4)

| Real \\ Predicho | `PETITION` | `COMPLAINT` | `CLAIM` | `SUGGESTION` |
|---|---:|---:|---:|---:|
| **`PETITION`** | 29 | 0 | 1 | 0 |
| **`COMPLAINT`** | 0 | 30 | 0 | 0 |
| **`CLAIM`** | 0 | 1 | 29 | 0 |
| **`SUGGESTION`** | 0 | 0 | 0 | 30 |

## 5. Rendimiento Técnico y Consumo de Tokens

| Métrica | Valor LLM (`ai_audits.latency_ms`) | End-to-End (incluye sanitización + BD) |
|---|---|---|
| Latencia promedio | `2.252 s` (`2251.7 ms`) | `2.296 s` |
| Latencia mínima | `1.411 s` (`1411 ms`) | `1.451 s` |
| Mediana (p50) | `2.196 s` (`2195.5 ms`) | `2.239 s` |
| Percentil 95 (p95) | `3.202 s` (`3201.8 ms`) | `3.240 s` |
| Latencia máxima | `4.769 s` (`4769 ms`) | `4.826 s` |

- **Total de tokens consumidos:** `103096`
- **Promedio de tokens por solicitud:** `859.13`

## 6. Seguridad y Cumplimiento Ley 1581 de 2012 (Sanitización PII)

| Evaluación | Registros evaluados | Casos con fuga | Tasa de fuga |
|---|---:|---:|---:|
| Banco completo persistido (`ai_audits.sanitized_text`) | 120 | 0 | **0.00%** |
| Subconjunto de 20 casos con PII colombiano inyectado (cédula, NIT, teléfono, correo, dirección, nombre) | 20 | 0 | **0.00%** |

## 7. Análisis Cualitativo de Casos Fallidos en Categoría (2 de 120)

### PQRS-022 (`PQRS-1DF0EA7A`, Claro) — Esperado: `PETITION` | Predicho: `CLAIM`
- **Prioridad (Esperada / Predicha):** `HIGH` / `HIGH` | **Área (Esperada / Predicha):** `ATENCION_USUARIO` / `ATENCION_USUARIO`
- **Justificación de etiqueta de referencia:** Petición prioritaria por afectación a comunidad rural y término vencido.
- **Justificación generada por el LLM (`decision_justification`):** Reclama la falta de respuesta dentro del plazo legal y solicita la habilitación urgente del servicio, con confirmación de la visita. La afectación a más de cuarenta familias y a servicios comunitarios justifica prioridad alta; Atención al Usuario debe gestionar la respuesta y el trámite.
- **Extracto del texto:** Respetuoso saludo. Como presidente de la junta de acción comunal de nuestra vereda e identificado como ciudadano con C.C. XXX, me dirijo con carácter urgente al área de Atención al Usuario en representación de más de cuarenta familias campesinas y de los estudiantes que dependen del centro comunitario rural.  El pasado 18 de febrero de 2025 radicamos personalmente una solicitud formal en la ventanilla municipal bajo el radicado 2025-XXXXX para...

### PQRS-070 (`PQRS-B962C93D`, Claro) — Esperado: `CLAIM` | Predicho: `COMPLAINT`
- **Prioridad (Esperada / Predicha):** `HIGH` / `HIGH` | **Área (Esperada / Predicha):** `JURIDICA` / `ATENCION_USUARIO`
- **Justificación de etiqueta de referencia:** Reclamo por vencimiento de plazo legal de respuesta con exigencia de cumplimiento.
- **Justificación generada por el LLM (`decision_justification`):** La solicitud expresa inconformidad por la falta de respuesta dentro del plazo legal y exige atención inmediata al derecho de petición. Es de alta prioridad por el vencimiento del término y la posible acción de tutela; corresponde a Atención al Usuario gestionar la respuesta.
- **Extracto del texto:** En ejercicio de mis derechos fundamentales consagrados en el artículo 23 de la Constitución Política, yo, ciudadano identificado con C.C. XXX y canal de notificaciones en el correo electrónico registrado XXX, radiqué formalmente el pasado 15 de septiembre de 2025 un derecho de petición de interés particular solicitando copias íntegras de mi expediente contractual, liquidaciones históricas y aclaración detallada sobre un cobro administrativo ap...
