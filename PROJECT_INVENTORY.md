# Inventario Técnico del Proyecto — SmartPQRS

> Inventario técnico elaborado a partir del código fuente, manifiestos, migraciones Alembic, pruebas ejecutadas y configuración de despliegue disponibles en el repositorio.

---

## 1. Visión general

**Nombre:** SmartPQRS (`PQRS Intelligent System`).

**Problema:** Las peticiones, quejas, reclamos y sugerencias pueden perderse, clasificarse incorrectamente o llegar a un área equivocada. Esto aumenta el riesgo de incumplir los plazos legales de la **Ley 1755 de 2015** y expone datos personales sensibles regulados por la **Ley 1581 de 2012**.

**Solución implementada:** Un motor de triaje inteligente que recibe solicitudes públicas, enmascara datos personales (PII) antes de consultar al LLM externo, clasifica y enruta con cascada resiliente, calcula plazos SLA en días hábiles colombianos, conserva auditoría completa (decisiones IA e intervenciones humanas) y expone un panel administrativo con control de acceso por roles (RBAC).

Flujo principal implementado:

1. Recibir la solicitud pública y los datos del ciudadano (con *rate limiting* IP).
2. Persistir la PQRS (`tickets`) y crear o reutilizar el solicitante (`claimants`).
3. Sanitizar el texto libre en 3 capas (Presidio + spaCy + regex colombiano).
4. Intentar clasificación estructurada con OpenAI (`gpt-6-luna` por defecto).
5. Aplicar heurística local o fallback fijo si la IA falla.
6. Resolver el área contra el catálogo (`areas`) y calcular el SLA legal determinista.
7. Persistir la auditoría IA (`ai_audits`) y los intentos fallidos (`ai_audit_attempts`).
8. Exponer dashboard, listado, detalle con línea de tiempo, alertas, gestión de áreas/funcionarios y auditoría en la SPA React + Vite.

---

## 2. Stack tecnológico

| Capa | Tecnología | Versión o referencia configurada |
|---|---|---|
| Backend HTTP | FastAPI | `>=0.110.0,<1.0.0` |
| Servidor ASGI | Uvicorn (`[standard]`) | `>=0.28.0,<1.0.0` |
| ORM | SQLAlchemy | `>=2.0.28,<3.0.0` |
| Validación y esquemas | Pydantic | `>=2.6.0,<3.0.0` |
| Configuración | `pydantic-settings` + `python-dotenv` | `>=2.2.0,<3.0.0` / `>=1.0.1,<2.0.0` |
| Base de datos | PostgreSQL | 16 (`postgres:16-alpine` en Docker) |
| Driver PostgreSQL | `psycopg[binary]` | `>=3.1.0,<4.0.0` |
| Migraciones | Alembic | `>=1.13.1,<2.0.0` (10 revisiones) |
| Clasificación IA | OpenAI Python SDK + *Structured Outputs* | Modelo configurable (`AI_MODEL_NAME`, por defecto `gpt-6-luna`) |
| Resiliencia IA | `tenacity` | `>=8.2.0` (hasta 3 intentos con backoff exponencial) |
| NLP / Sanitización PII | Microsoft Presidio + spaCy | `presidio-analyzer/anonymizer >=2.2.0`, `spacy >=3.7.0`, modelo `es_core_news_md` |
| Calendario legal | `holidays-co-full` | `>=1.1.0` |
| Autenticación | `PyJWT` + `passlib[bcrypt]` + `bcrypt` | `PyJWT >=2.8.0`; `bcrypt >=4.0,<5.0` |
| Frontend activo (`frontend/`) | React + TypeScript + Vite | React `^18.3.1`, TypeScript `^5.7.2`, Vite `^6.0.6` |
| UI y estilos frontend | TailwindCSS + Radix UI (`shadcn/ui`) + Lucide + Sonner | TailwindCSS `^3.4.17`, `lucide-react ^0.468.0`, `sonner ^1.7.1` |
| Estado, formularios y gráficas | TanStack Query + Zustand + Axios + RHF + Zod + Recharts | Query `^5.62.0`, Zustand `^5.0.2`, Axios `^1.7.9`, Zod `^3.24.1`, Recharts `^2.15.0` |
| Frontend legado (`frontend_streamlit_legacy/`) | Streamlit + httpx + pandas | Archivado como referencia histórica del MVP inicial |
| Contenedores y PaaS | Docker + Docker Compose + Heroku | `Dockerfile` raíz (unificado), `heroku.yml` |
| CI/CD | GitHub Actions | Python 3.12, PostgreSQL 16, `pytest` + Codecov + Docker build smoke test |
| Pruebas | `pytest`, `pytest-cov`, `pytest-mock`, `httpx`, `Vitest`, `axe-core` | Backend `pytest` + Frontend `vitest` (accesibilidad) |

Las restricciones de seguridad para dependencias transitivas están fijadas en [backend/constraints.txt](backend/constraints.txt) (`msgpack>=1.2.3`, `urllib3>=2.8.0`, `setuptools>=78.1.1`).

---

## 3. Funcionalidades por historia de usuario

| HU | Descripción | Archivos clave | Cobertura |
|---|---|---|---|
| HU-07 | Clasificación del área responsable mediante IA, resolución contra el catálogo y área predeterminada segura (`ATENCION_USUARIO`) | `backend/app/services/classifier.py`, `backend/app/services/area_service.py`, `backend/app/schemas/classification.py` | `tests/unit/test_classifier.py`, `tests/unit/test_area_service.py` |
| HU-08 | Persistencia de decisión, justificación, texto original/sanitizado, proveedor, modelo y metadata | `backend/app/models/audit.py`, `backend/app/services/audit_service.py`, `backend/app/routers/audit.py`, `backend/app/schemas/audit.py` | `tests/integration/test_audit_router.py` |
| HU-09 | Cascada OpenAI con reintentos, heurística local y fallback fijo; registro de intentos fallidos | `backend/app/services/classifier.py`, `backend/app/services/heuristic_classifier.py`, `backend/app/models/audit_attempt.py`, `backend/app/services/audit_service.py` | `tests/unit/test_classifier_cascade.py`, `tests/unit/test_heuristic_classifier.py`, `tests/integration/test_tickets_router.py` |
| HU-10 / SLA | Cálculo determinista de fechas de vencimiento en días hábiles colombianos y salvaguarda para `CONSULTATION` | `backend/app/services/sla.py`, `backend/app/services/ticket_service.py` | `tests/unit/test_sla.py`, `tests/integration/test_sla_validation.py` |
| HU-12 | Alertas para PQRS vencidas (`OVERDUE`) y próximas a vencer (`DUE_SOON`), excluyendo `RESOLVED`/`CLOSED` | `backend/app/routers/alert.py`, `backend/app/schemas/alert.py` | `tests/integration/test_alerts_router.py` |
| HU-13 | Autenticación JWT, refresh rotativo por familia, blacklist, rate limiting en login y RBAC jerárquico | `backend/app/routers/auth.py`, `backend/app/core/security.py`, `backend/app/core/auth_deps.py`, `backend/app/models/funcionario.py`, `refresh_token.py`, `token_blacklist.py` | `tests/integration/test_auth_router.py` |
| HU-14 | Listado paginado y filtrable por tipo, estado, área, prioridad y validación SLA, acotado al área para `ANALISTA` | `backend/app/routers/ticket.py`, `backend/app/schemas/ticket.py` | `tests/integration/test_tickets_list_router.py` |
| HU-15 | Reasignación manual de área responsable (`PATCH /pqrs/{id}/area`) sin alterar estado ni SLA | `backend/app/routers/ticket.py`, `backend/app/services/ticket_service.py`, `backend/app/schemas/ticket.py` | `tests/unit/test_hu15_hu19_endpoints.py` |
| HU-16 | Detalle integral de PQRS (`GET /pqrs/{id}`) con solicitante, SLA, IA y timeline cronológico (`IA` vs `HUMANO`) | `backend/app/routers/ticket.py`, `backend/app/services/ticket_service.py`, `backend/app/schemas/ticket.py` | `tests/unit/test_hu15_hu19_endpoints.py` |
| HU-17 | Histórico completo de auditoría técnica de IA (`GET /pqrs/{id}/auditoria-ia`) restringido a `SUPERVISOR` y `MASTER` | `backend/app/routers/audit.py`, `backend/app/models/audit.py`, `backend/app/schemas/audit.py` | `tests/unit/test_hu15_hu19_endpoints.py`, `tests/integration/test_audit_router.py` |
| HU-18 | Auditoría de intervenciones humanas (`change_audits`) y cambio manual de prioridad (`PATCH /pqrs/{id}/prioridad`) | `backend/app/routers/ticket.py`, `backend/app/services/change_audit_service.py`, `backend/app/models/audit.py` | `tests/unit/test_hu15_hu19_endpoints.py` |
| HU-19 | Dashboard de métricas agregadas en tiempo real (`GET /dashboard/metricas`) por tipo, área, prioridad y SLA | `backend/app/routers/dashboard.py`, `backend/app/services/dashboard_service.py`, `backend/app/schemas/dashboard.py` | `tests/unit/test_hu15_hu19_endpoints.py` |
| SHU-12-1 | Sanitización PII colombiana (`CO_CEDULA`, `CO_NIT`, `CO_ADDRESS`, `PHONE_NUMBER`, `EMAIL_ADDRESS`, `PERSON`) en 3 capas anti falsos positivos | `backend/app/services/sanitizer_service.py`, `REVISION_SANITIZER_FIX_NER.md` | `tests/unit/test_sanitizer.py` |

Además, el catálogo de áreas está cubierto por `tests/integration/test_areas_router.py` y las estadísticas por fuente por `tests/integration/test_stats_router.py`; despliegue CORS y estático SPA están cubiertos en `tests/unit/test_cors.py` y `tests/unit/test_heroku_deploy.py`.

---

## 4. Arquitectura

```mermaid
graph TB
    Browser[Ciudadano / Funcionario] --> Frontend[Frontend React + Vite SPA]
    Frontend -->|HTTP + Bearer JWT| API[API FastAPI]
    API -->|Opcional en Heroku: /app/static| Frontend
    API --> DB[(PostgreSQL 16)]
    API --> Presidio[Microsoft Presidio]
    Presidio --> spaCy[spaCy es_core_news_md]
    API --> OpenAI[Proveedor OpenAI configurado]
    API --> Audit[(ai_audits + change_audits)]
```

### Estructura principal

```text
pqrs-intelligent-system/
├── .github/workflows/
│   └── test.yml                   # CI: PostgreSQL 16, pytest, cobertura y Docker smoke test
├── backend/
│   ├── app/
│   │   ├── core/                  # config, database, security, auth_deps, rate_limit
│   │   ├── models/                # 10 tablas SQLAlchemy
│   │   ├── routers/               # auth, ticket, area, audit, stats, alert, dashboard, health
│   │   ├── schemas/               # contratos Pydantic v2
│   │   └── services/              # classifier, heuristic_classifier, sanitizer_service, sla, etc.
│   ├── alembic/versions/          # 10 migraciones (hasta b2c3d4e5f6a7)
│   ├── reports/                   # informe, JSON, CSV y capturas de validación (120 PQRS)
│   ├── tests/                     # pruebas unitarias (9 módulos) e integración (8 módulos)
│   ├── scripts/                   # create_master.py, diagnose_sanitizer.py, run_benchmark_report.py
│   ├── Dockerfile
│   ├── requirements.txt
│   └── constraints.txt
├── data/banco_pruebas/            # banco sintético de 120 PQRS (.json, .csv, reporte_distribucion.md)
├── docs/                          # CONTRATOS_API_HU15_HU19.md y auditoria_prompt/
├── frontend/                      # SPA React 18 + TypeScript + Vite + TailwindCSS (activa)
│   └── src/
│       ├── api/                   # cliente Axios + refresh automático y módulos por recurso
│       ├── components/            # auth guards, layout Public/Admin y componentes UI Radix
│       ├── pages/                 # Landing, Radicar, Login y vistas admin/*
│       ├── stores/                # Zustand (authStore, themeStore)
│       ├── lib/                   # dates, errors, labels, utils
│       ├── test/                  # a11y.test.tsx (Vitest + axe-core)
│       └── types/                 # contratos TypeScript de la API
├── frontend_streamlit_legacy/     # MVP anterior en Streamlit (archivado)
├── scripts/                       # validar_banco_pqrs.py
├── Dockerfile                     # build unificado Node 20 + Python 3.12 (SPA + API)
├── docker-compose.yml             # servicios locales api y db
├── heroku.yml                     # manifiesto build/release/run para Heroku
└── PROJECT_INVENTORY.md
```

`backend/app/main.py` registra los routers de negocio (`stats`, `alert`, `audit`, `area`, `dashboard`, `ticket`) bajo ambos prefijos `/api/v1` y `/api`. Autenticación utiliza `/api/auth`; salud utiliza `/health`; y cuando existe `backend/static/index.html`, FastAPI monta `/assets` y un *catch-all* SPA para servir la aplicación React desde el mismo origen.

---

## 5. Endpoints REST implementados

> Los routers de PQRS (salvo `POST /pqrs/`), áreas, auditoría, alertas, estadísticas y dashboard requieren token Bearer JWT.

| Método | Endpoint | Descripción | Auth / RBAC |
|---|---|---|---|
| POST | `/api/v1/pqrs/` | Crea una PQRS, sanitiza, clasifica, enruta, calcula SLA y persiste auditoría | No (público con rate limit IP) |
| POST | `/api/v1/pqrs/classify-poc` | Clasificación aislada para pruebas de concepto | Sí |
| GET | `/api/v1/pqrs/` | Lista PQRS con filtros (`ticket_type`, `status`, `area_id`, `priority`, `needs_sla_validation`) y paginación | Sí (`ANALISTA` ve solo su área) |
| GET | `/api/v1/pqrs/{ticket_id}` | Detalle completo con solicitante, SLA, IA y timeline `IA`/`HUMANO` (HU-16) | Sí (`ANALISTA` solo su área) |
| PATCH | `/api/v1/pqrs/{tracking_number}/tipo` | Cambia tipo, recalcula SLA y registra cambio en `change_audits` | Sí (`ANALISTA` solo su área) |
| PATCH | `/api/v1/pqrs/{ticket_id}/area` | Reasigna área activa sin alterar estado ni SLA (HU-15) | Sí (`ANALISTA` solo su área) |
| PATCH | `/api/v1/pqrs/{ticket_id}/prioridad` | Cambia prioridad sin alterar estado ni SLA (HU-18) | Sí (`ANALISTA` solo su área) |
| GET | `/api/v1/pqrs/alerts` | Lista alertas `OVERDUE` y `DUE_SOON` (o filtro por nivel) con paginación | Sí (`ANALISTA` solo su área) |
| GET | `/api/v1/pqrs/stats` | Estadísticas de auditorías por fuente (`openai`/`heuristic`/`fallback`), global y 24 h | Sí (`ANALISTA` solo su área) |
| GET | `/api/v1/pqrs/{tracking_number}/audit` | Última auditoría IA de una PQRS | Sí (`ANALISTA` solo su área) |
| GET | `/api/v1/pqrs/{ticket_id}/auditoria-ia` | Histórico cronológico completo de decisiones IA (HU-17) | Sí, `SUPERVISOR` o `MASTER` |
| GET | `/api/v1/dashboard/metricas` | Métricas agregadas en tiempo real por tipo, área, prioridad y SLA (HU-19) | Sí (`ANALISTA` solo su área) |
| GET | `/api/v1/areas/` | Lista áreas ordenadas por nombre | Sí |
| GET | `/api/v1/areas/{area_id}` | Consulta un área por ID | Sí |
| POST | `/api/v1/areas/` | Crea un área | Sí, `MASTER` |
| PATCH | `/api/v1/areas/{area_id}` | Actualiza un área | Sí, `MASTER` |
| POST | `/api/auth/login` | Valida credenciales y emite `access_token` + `refresh_token` | No (rate limit 5 fallos / 5 min) |
| POST | `/api/auth/refresh` | Rota `refresh_token` y detecta reuso por `family_id` | No |
| POST | `/api/auth/logout` | Revoca `access_token` en blacklist y marca `refresh_token` como usado | Sí |
| GET | `/api/auth/me` | Devuelve perfil del funcionario autenticado | Sí |
| POST | `/api/auth/funcionarios` | Crea funcionario sujeto a reglas de rol/área | Sí, `MASTER` |
| GET | `/health` | Healthcheck HTTP de la API | No |
| GET | `/` | Sirve `static/index.html` si existe o JSON operativo de la API | No |

---

## 6. Modelo de datos

El esquema contiene **10 tablas SQLAlchemy**:

| Tabla | Propósito y relaciones principales |
|---|---|
| `tickets` | PQRS: radicado único, texto original, tipo, prioridad, estado, área, fechas de radicación/vencimiento y bandera `needs_sla_validation`. Pertenece a un `claimant` y se relaciona con `ai_audits`, `ai_audit_attempts` y `change_audits`. |
| `areas` | Catálogo de áreas con código, nombre, email del manager, estado activo y bandera `is_default`. |
| `claimants` | Ciudadanos; documento único, tipo de documento, nombre, email y teléfono. |
| `ai_audits` | Decisiones IA de una PQRS; texto original y sanitizado, justificación, sugerencias, proveedor/modelo, fuente, tokens, latencia, confianza y `raw_response` JSONB. |
| `ai_audit_attempts` | Historial de intentos fallidos de clasificación contra el proveedor IA. |
| `change_audits` | Historial de intervenciones humanas (`funcionario_id`, `responsible_user`, `event_type`, `modified_field`, `old_value`, `new_value`, `change_reason`). |
| `funcionarios` | Usuarios del panel con rol `MASTER`, `SUPERVISOR` o `ANALISTA`; `ANALISTA` ligado obligatoriamente a un `area_id`. |
| `refresh_tokens` | Refresh tokens almacenados como hash SHA-256, expiración, bandera `used` y `family_id`. |
| `token_blacklist` | `jti` de access tokens revocados y fecha de expiración. |
| `login_attempts` | Intentos exitosos/fallidos usados para *rate limiting* por usuario. |

Enums funcionales:

- **Tipos:** `PETITION`, `COMPLAINT`, `CLAIM`, `SUGGESTION`, `INFORMATION_REQUEST`, `CONSULTATION`.
- **Prioridades:** `HIGH`, `MEDIUM`, `LOW`.
- **Estados:** `RECEIVED`, `IN_PROGRESS`, `RESOLVED`, `CLOSED`.
- **Niveles de alerta:** `OVERDUE`, `DUE_SOON`, `NORMAL`, `NO_DUE_DATE`.

La migración `152499059c9e_rename_departments_to_areas_and_seed.py` siembra las 10 áreas del catálogo (`ATENCION_USUARIO` por defecto, `FACTURACION`, `CARTERA`, `VENTAS`, `SOPORTE_TECNICO`, `TI`, `LOGISTICA`, `TALENTO_HUMANO`, `ADMINISTRACION`, `JURIDICA`).

---

## 7. Seguridad implementada

- **Access JWT:** firmado con HS256 (por defecto), expiración configurable (`60` min en Compose), `sub`, `role`, `jti` y `token_type`.
- **Refresh rotativo:** duración de `7` días; cada renovación marca el token anterior como usado y el reuso invalida toda la familia (`family_id`).
- **Blacklist:** `logout` registra el `jti` del access token hasta su expiración.
- **Rate limiting en login:** cinco intentos fallidos por `username` en 5 minutos producen `429`.
- **Rate limiting en radicación pública:** `SlidingWindowRateLimiter` por IP en memoria (`15` solicitudes / `60` s por defecto, configurable con `PUBLIC_PQRS_RATE_LIMIT_MAX` y `PUBLIC_PQRS_RATE_LIMIT_WINDOW_SECONDS`).
- **RBAC y alcance por área:** jerarquía `MASTER > SUPERVISOR > ANALISTA`. Un `ANALISTA` solo ve y modifica tickets de su área; `SUPERVISOR` accede a auditoría IA completa; `MASTER` administra áreas y funcionarios.
- **Contraseñas:** `passlib` con `bcrypt`.
- **Sanitización PII en 3 capas (`SHU-12-1`):** Presidio + spaCy `es_core_news_md` + regex colombianos enmascaran `EMAIL_ADDRESS` (`[MASKED_EMAIL]`), `PHONE_NUMBER` (`[MASKED_PHONE]`), `PERSON` (`[MASKED_NAME]`), `CO_CEDULA` (`[MASKED_DOCUMENT]`), `CO_NIT` (`[MASKED_NIT]`) y `CO_ADDRESS` (`[MASKED_ADDRESS]`), ignorando `MISC` (Capa C), exigiendo `score >= 0.85` en `PERSON` (Capa B) y aplicando `ALLOWLIST_TOKENS` + filtro de inicio de oración (Capa A). Incluye fallback regex determinista si Presidio/spaCy no cargan; si ocurriera una excepción inesperada en tiempo de ejecución, registra el error y retorna el texto original.
- **CORS:** orígenes permitidos configurables mediante `CORS_ORIGINS` con `allow_credentials=True`.
- **Contenedor y dependencias:** runtime con usuario no-root `appuser`, `tini`, `healthcheck` y pines de seguridad en `backend/constraints.txt`.

---

## 8. Frontend activo (React + Vite)

Punto de entrada de rutas: [frontend/src/App.tsx](frontend/src/App.tsx).

- **Vistas públicas (`PublicLayout`):**
  - `/` (`LandingPage`): presentación de capacidades del sistema y acceso a radicación o login.
  - `/radicar` (`RadicarPage`): asistente de 3 pasos (datos del solicitante, detalle de la solicitud y confirmación con copia del radicado) validado con React Hook Form + Zod.
  - `/login` (`LoginPage`): inicio de sesión para funcionarios con redirección automática al panel.
- **Panel administrativo (`AdminLayout`, protegido con `RequireAuth` y `RequireRole`):**
  - `/admin/dashboard` (`DashboardPage`): KPIs y gráficas Recharts (por tipo, área, prioridad, cumplimiento SLA y fuente de clasificación).
  - `/admin/pqrs` (`PqrsListPage`): tabla paginada con filtros por estado, prioridad, área y tipo, más búsqueda local por radicado/área.
  - `/admin/pqrs/:id` (`PqrsDetailPage`): ficha completa del solicitante, SLA, justificación IA, línea de tiempo `IA` vs `HUMANO`, historial técnico de auditoría IA (para `SUPERVISOR`/`MASTER`) y modales de cambio de tipo, reasignación de área y cambio de prioridad.
  - `/admin/alertas` (`AlertsPage`): listado de PQRS vencidas y próximas a vencer filtrables por nivel.
  - `/admin/areas` (`AreasPage`): consulta del catálogo (`SUPERVISOR`/`MASTER`) y creación/edición (`MASTER`).
  - `/admin/funcionarios` (`FuncionariosPage`): registro de nuevos analistas, supervisores o masters (exclusivo `MASTER`).
- **Cliente HTTP y UX:** interceptores Axios en [frontend/src/api/client.ts](frontend/src/api/client.ts) con cola de renovación automática de `access_token` ante respuestas `401`, carga perezosa (*lazy loading*) de páginas, soporte de tema claro/oscuro (`themeStore.ts`) y pruebas automatizadas de accesibilidad con `axe-core`.
- **Legado:** el prototipo inicial en Streamlit se conserva archivado en [frontend_streamlit_legacy/](frontend_streamlit_legacy/).

---

## 9. Infraestructura y calidad

### Despliegue
- **Local (`docker-compose.yml`):** servicios `db` (`postgres:16-alpine` con volumen y healthcheck) y `api` ([backend/Dockerfile](backend/Dockerfile) multi-stage con `alembic upgrade head` automático).
- **Unificado / Heroku ([Dockerfile](Dockerfile) raíz + [heroku.yml](heroku.yml)):** Stage 1 (`node:20-alpine`) compila `frontend/dist` con `VITE_API_BASE_URL=/api/v1`; Stage 2 (`python:3.12-slim`) instala dependencias backend + `es_core_news_md` y copia el frontend compilado a `/app/static` para servir API y SPA desde FastAPI.

### CI/CD
[`.github/workflows/test.yml`](.github/workflows/test.yml) ejecuta:
- Job `test`: PostgreSQL 16, Python 3.12, `requirements-dev.txt`, descarga de `es_core_news_md`, `alembic upgrade head`, `pytest` con reporte de cobertura XML para Codecov.
- Job `docker-build`: construcción de imagen con Buildx y *smoke test* HTTP sobre `/` y `/health`.

### Migraciones
Existen **10 archivos de migración** en `backend/alembic/versions/` hasta la revisión cabeza `b2c3d4e5f6a7`:
1. `6e820bd17449_initial_ticket_schema.py` — esquema inicial de tickets, solicitantes y departamentos.
2. `8c4f1a2b3d4e_add_funcionarios_table.py` — tabla `funcionarios` y enum de roles.
3. `152499059c9e_rename_departments_to_areas_and_seed.py` — renombrado a `areas` y siembra de las 10 áreas.
4. `05607d0df446_add_original_and_sanitized_text_to_ai_.py` — textos original y sanitizado en `ai_audits`.
5. `0260da80b911_rename_areas_pkey.py` — ajuste de clave primaria en `areas`.
6. `a1b2c3d4e5f6_add_auth_token_tables.py` — `refresh_tokens`, `token_blacklist` y `login_attempts`.
7. `9d5e6f7a8b9c_add_ticket_filter_indexes.py` — índices compuestos/individuales para filtros de tickets.
8. `f7c866f6b757_add_ticket_types_sla_validation_and_.py` — tipos `INFORMATION_REQUEST`/`CONSULTATION`, `needs_sla_validation` y tabla `change_audits`.
9. `fc9b7aa1bd27_add_ai_audit_attempts_and_.py` — tabla `ai_audit_attempts` y `classification_source`.
10. `b2c3d4e5f6a7_audit_hu17_hu18_enhancements.py` — soporte multi-auditoría IA por ticket y columna `funcionario_id` en `change_audits`.

### Pruebas verificadas y validación sintética
- **Backend (`pytest` contra PostgreSQL):** **262 pruebas aprobadas, 1 `xfail` esperado** (`test_default_area_is_unique`), repartidas en 9 módulos unitarios (`backend/tests/unit/`) y 8 módulos de integración (`backend/tests/integration/`).
- **Frontend (`npm run test:a11y` con Vitest + `axe-core`):** **3/3 pruebas de accesibilidad aprobadas** en `/radicar`, `/login` y `/admin/dashboard` ([a11y.test.tsx](frontend/src/test/a11y.test.tsx)).
- **Validación con banco sintético (120 PQRS, OpenAI `gpt-6-luna` + Presidio):** F1 macro `0.9833` (`98.33%` en 4 categorías homologadas), precisión en área `88.33%` y prioridad `70.83%`, latencia promedio LLM `2.252 s`, y `0.00%` de fuga PII en 120 solicitudes y 20 casos con PII inyectado. Evidencia auditable en [INFORME_VALIDACION_BANCO_PQRS.md](backend/reports/INFORME_VALIDACION_BANCO_PQRS.md), [benchmark_resultados_120.json](backend/reports/benchmark_resultados_120.json) y [benchmark_detalle_120.csv](backend/reports/benchmark_detalle_120.csv).

---

## 10. Resumen de métricas técnicas del repositorio

| Métrica | Estado verificado |
|---|---|
| Endpoints explícitos | 23 rutas HTTP (más *catch-all* SPA cuando existe `static/index.html`) |
| Tablas SQLAlchemy | 10 |
| Migraciones Alembic | 10 archivos (cabeza `b2c3d4e5f6a7`) |
| Pruebas Backend (`pytest`) | 262 aprobadas, 1 `xfail` esperado |
| Pruebas Frontend (`vitest` a11y) | 3 aprobadas (`axe-core`) |
| Validación sintética (120 PQRS) | F1 macro `0.9833`, latencia promedio `2.252 s`, fuga PII `0.00%` |
| Historias implementadas | HU-07, HU-08, HU-09, HU-10/SLA, HU-12, HU-13, HU-14, HU-15, HU-16, HU-17, HU-18, HU-19 y SHU-12-1 |

---

## 11. Decisiones arquitectónicas

1. **Cascada de clasificación:** OpenAI con *Structured Outputs*, después heurística local por palabras clave y finalmente fallback fijo `PETITION`/`MEDIUM`/`ATENCION_USUARIO`. La radicación nunca se bloquea por fallas del LLM.
2. **Sanitización previa en 3 capas:** Presidio + spaCy `es_core_news_md` enmascara PII antes de invocar al LLM, conservando ambos textos en `ai_audits` para trazabilidad y evitando falsos positivos en español mediante `ALLOWLIST_TOKENS` y filtro posicional.
3. **Resolución segura contra catálogo:** códigos desconocidos, áreas inactivas o ausentes se resuelven al área predeterminada (`ATENCION_USUARIO`).
4. **SLA determinista:** cálculo fuera del LLM usando días hábiles colombianos (`holidays-co-full`), con validación humana obligatoria para `CONSULTATION`.
5. **Auditoría dual (IA + Humana):** `ai_audits`, `ai_audit_attempts` y `change_audits` permiten reconstruir una línea de tiempo completa por PQRS.
6. **RBAC jerárquico y alcance por área:** aislamiento por área para `ANALISTA` y acceso restringido a auditoría técnica IA para `SUPERVISOR`/`MASTER`.
7. **Contenedores multi-stage y no-root:** optimización de imagen y reducción de superficie de ataque en producción.
8. **SPA React + Vite con opción unificada:** interfaz de producción desacoplada con TypeScript/Tailwind/Radix que además puede compilarse dentro del contenedor FastAPI para despliegues de un solo servicio en Heroku.

---

## 12. Repositorio y flujo completo de demostración

**Repositorio:** [Sagamo-max/pqrs-intelligent-system](https://github.com/Sagamo-max/pqrs-intelligent-system)

Flujo end-to-end del sistema en producción:

1. Ciudadano radica una solicitud desde `/radicar` (`POST /api/v1/pqrs/`, público con *rate limit*) y obtiene su código `PQRS-XXXXXXXX`.
2. Backend sanitiza el texto, clasifica con OpenAI (o cascada), calcula el SLA legal y guarda `tickets`, `ai_audits` y `ai_audit_attempts`.
3. Funcionario inicia sesión en `/login` (`POST /api/auth/login`) y accede al panel administrativo.
4. En `/admin/dashboard` consulta métricas agregadas en tiempo real y distribución por fuente IA/heurística/fallback.
5. En `/admin/pqrs` y `/admin/pqrs/:id` filtra radicados, inspecciona la línea de tiempo `IA`/`HUMANO`, revisa la auditoría técnica IA (`SUPERVISOR`/`MASTER`) o ejecuta intervenciones auditadas (cambio de tipo, área o prioridad).
6. En `/admin/alertas` monitorea solicitudes `OVERDUE` o `DUE_SOON`.
7. Al cerrar sesión (`POST /api/auth/logout`), el access token entra en `token_blacklist` y el refresh token queda invalidado.
