# SmartPQRS — PQRS Intelligent System

Sistema para recibir, sanitizar, clasificar, priorizar y dar trazabilidad auditable a Peticiones, Quejas, Reclamos y Sugerencias (PQRS), alineado con la **Ley 1755 de 2015** (plazos en días hábiles colombianos) y la **Ley 1581 de 2012** (protección y enmascaramiento de datos personales).

[![Tests](https://github.com/Sagamo-max/pqrs-intelligent-system/actions/workflows/test.yml/badge.svg)](https://github.com/Sagamo-max/pqrs-intelligent-system/actions/workflows/test.yml)

---

## Stack Tecnológico

- **Backend (`backend/`):** Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL 16 (`psycopg` v3), Microsoft Presidio + spaCy (`es_core_news_md`), OpenAI Python SDK (*Structured Outputs*), `tenacity`, `holidays-co-full`, `PyJWT` + `passlib[bcrypt]`.
- **Frontend activo (`frontend/`):** React 18, TypeScript, Vite 6, TailwindCSS v3, Radix UI (`shadcn/ui`), TanStack Query v5, Zustand, Axios, React Hook Form + Zod, Recharts, `date-fns`, Vitest + `axe-core`.
- **Infraestructura y despliegue:**
  - **Local:** Docker Compose (`db` PostgreSQL 16 Alpine + `api` FastAPI).
  - **Contenedor unificado (Heroku Container Stack):** `Dockerfile` raíz multi-stage (Node 20 compila `frontend/dist` y Python 3.12 lo sirve como SPA estática desde FastAPI) + `heroku.yml`.
  - **Servicios desacoplados (Railway):** servicio `backend` (`/backend`) y servicio `frontend` (`/frontend`) mediante `frontend/railway.toml` (Railpack + `serve`).
- **CI/CD:** GitHub Actions (`.github/workflows/test.yml`) con PostgreSQL 16, migraciones Alembic, `pytest` con cobertura y *smoke test* de imagen Docker.

---

## Capacidades Implementadas

- **Radicación ciudadana pública (`POST /api/v1/pqrs/`):** Wizard en `/radicar` con reutilización de solicitante (`claimants`), generación de radicado único (`PQRS-<8 hex>`) y *rate limiting* IP de ventana deslizante.
- **Sanitización previa de PII en 3 capas (`SHU-12-1`):** Presidio + spaCy (`es_core_news_md`) + reglas regex colombianas (`CO_CEDULA`, `CO_NIT`, `CO_ADDRESS`, `PHONE_NUMBER`, `EMAIL_ADDRESS`, `PERSON`), ignorando `MISC`, aplicando umbral `0.85` en `PERSON` y filtrando falsos positivos con `ALLOWLIST_TOKENS` y filtro posicional de inicio de oración (con fallback regex determinista).
- **Motor de triaje IA en cascada resiliente (`HU-07`, `HU-09`):**
  1. **OpenAI** (*Structured Outputs* hacia `TicketClassification`) con hasta 3 reintentos exponenciales (`tenacity`).
  2. **Heurística local** por palabras clave normalizadas sobre 9 áreas especializadas si OpenAI no está disponible.
  3. **Fallback fijo seguro** (`PETITION`, `MEDIUM`, `ATENCION_USUARIO`) para no bloquear nunca la radicación.
- **Cálculo determinista de SLA legal (`HU-10`):** Días hábiles colombianos (`holidays-co-full`): `15` días para `PETITION`, `CLAIM`, `COMPLAINT`, `SUGGESTION`; `10` días para `INFORMATION_REQUEST`; y salvaguarda legal (`due_date = NULL`, `needs_sla_validation = True`) para `CONSULTATION`.
- **Trazabilidad, auditoría y gestión (`HU-08`, `HU-12`, `HU-14` a `HU-19`):**
  - Listado paginado y filtrable, detalle 360° con línea de tiempo `IA` vs `HUMANO` (`GET /api/v1/pqrs/{id}`).
  - Reclasificación de tipo con recálculo SLA, reasignación manual de área y cambio manual de prioridad registrados en `change_audits`.
  - Auditoría técnica IA (`ai_audits` y `ai_audit_attempts`) restringida a `SUPERVISOR` y `MASTER` en `/auditoria-ia`.
  - Alertas SLA (`OVERDUE`, `DUE_SOON`, `NORMAL`, `NO_DUE_DATE`) y dashboard agregado en tiempo real (`GET /api/v1/dashboard/metricas`).
- **Seguridad y RBAC (`HU-13`):** JWT (`access_token` + `refresh_token` rotativo con detección de reuso por `family_id`), `token_blacklist` en logout, *rate limiting* de login (`429` tras 5 fallos en 5 minutos) y jerarquía `MASTER > SUPERVISOR > ANALISTA` (con visibilidad acotada por área para `ANALISTA`).

---

## Inicio Rápido Local

### 1. Backend (API + PostgreSQL)

Requiere Docker Desktop (o una instancia PostgreSQL 16 local):

```bash
docker compose up -d
```

La API queda disponible en `http://localhost:8000` (Swagger en `http://localhost:8000/docs`) y PostgreSQL en `localhost:5432`.

### 2. Frontend (React + Vite)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

La aplicación web queda disponible en `http://localhost:5173`.

---

## Opciones de Despliegue

1. **Docker Compose (desarrollo local):** `docker compose up -d` levanta `db` y `api` ejecutando `alembic upgrade head`.
2. **Heroku Container Stack (despliegue unificado):** el [Dockerfile](Dockerfile) raíz compila `frontend/dist` y lo copia a `/app/static` para que FastAPI sirva tanto la API (`/api/v1/*`, `/api/auth/*`, `/health`) como la SPA desde un solo puerto, orquestado con [heroku.yml](heroku.yml).
3. **Railway (servicios independientes):** despliegue separado del backend (`backend/`) y del frontend (`frontend/` mediante [frontend/railway.toml](frontend/railway.toml)), enlazando `VITE_API_BASE_URL` y `CORS_ORIGINS`.

---

## Estructura del Repositorio

```text
pqrs-intelligent-system/
├── .github/workflows/         # CI/CD (test.yml: pytest + cobertura + docker smoke test)
├── backend/                   # API FastAPI, modelos, servicios, Alembic (10 migraciones) y pytest
├── data/banco_pruebas/        # Banco sintético de 120 PQRS y reporte de distribución
├── docs/                      # Contratos API (HU-15..HU-19) y auditoría del prompt
├── frontend/                  # Aplicación web React + TypeScript + Vite + TailwindCSS (activa)
├── frontend_streamlit_legacy/ # Prototipo anterior en Streamlit (archivado como referencia)
├── scripts/                   # Scripts auxiliares de validación del banco de pruebas
├── Dockerfile                 # Build unificado Node 20 + Python 3.12 (SPA + API)
├── docker-compose.yml         # Servicios locales api y db
├── heroku.yml                 # Configuración build/release/run para Heroku Container
├── PROJECT_INVENTORY.md       # Inventario técnico detallado del sistema
├── INTEGRACION_SANITIZER.md   # Registro de integración selectiva del sanitizer PII
└── REVISION_SANITIZER_FIX_NER.md # Calibración en 3 capas para falsos positivos NER
```

---

## Documentación Adicional

- **Inventario técnico completo:** [PROJECT_INVENTORY.md](PROJECT_INVENTORY.md)
- **Backend (configuración, seguridad, migraciones y riesgos CVE):** [backend/README.md](backend/README.md)
- **Pruebas del backend:** [backend/tests/README.md](backend/tests/README.md)
- **Frontend activo (scripts, rutas RBAC y arquitectura):** [frontend/README.md](frontend/README.md)
- **Despliegue del frontend en Railway:** [frontend/README_DEPLOY.md](frontend/README_DEPLOY.md)
- **Contratos API HU-15 a HU-19:** [docs/CONTRATOS_API_HU15_HU19.md](docs/CONTRATOS_API_HU15_HU19.md)
- **Sanitización PII y calibración NER:** [INTEGRACION_SANITIZER.md](INTEGRACION_SANITIZER.md) y [REVISION_SANITIZER_FIX_NER.md](REVISION_SANITIZER_FIX_NER.md)
- **Banco sintético de 120 PQRS:** [data/banco_pruebas/reporte_distribucion.md](data/banco_pruebas/reporte_distribucion.md)
- **Prototipo legado Streamlit:** [frontend_streamlit_legacy/README.md](frontend_streamlit_legacy/README.md)
