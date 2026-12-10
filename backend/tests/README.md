# Pruebas del Backend

Este directorio contiene la suite de pruebas unitarias y de integración del backend de SmartPQRS, validando reglas de negocio, cumplimiento SLA de la Ley 1755 de 2015, sanitización PII (Ley 1581 de 2012), seguridad JWT/RBAC, despliegue y contratos de la API.

## Requisitos

- PostgreSQL 16 (por el uso de tipos nativos `UUID`, `JSONB` y enums).
- Variable de entorno `TEST_DATABASE_URL` apuntando a una base de datos aislada y diferente de `DATABASE_URL` (`tests/conftest.py` aborta la ejecución si coinciden).
- Modelo de lenguaje en español de spaCy **`es_core_news_md`** instalado.

## Estructura de la suite

- `tests/unit/` (9 módulos): clasificador (`test_classifier.py`, `test_classifier_cascade.py`), heurística (`test_heuristic_classifier.py`), sanitizador (`test_sanitizer.py`), SLA (`test_sla.py`), servicio de áreas (`test_area_service.py`), endpoints HU-15 a HU-19 (`test_hu15_hu19_endpoints.py`), CORS (`test_cors.py`) y despliegue unificado Heroku/SPA (`test_heroku_deploy.py`).
- `tests/integration/` (8 módulos): `test_tickets_router.py`, `test_tickets_list_router.py`, `test_audit_router.py`, `test_alerts_router.py`, `test_stats_router.py`, `test_areas_router.py`, `test_auth_router.py` y `test_sla_validation.py`.

## Ejecución local

1. Activa tu entorno virtual e instala dependencias de desarrollo:
   ```powershell
   pip install -r requirements-dev.txt
   python -m spacy download es_core_news_md
   ```

2. Configura `TEST_DATABASE_URL` (base aislada) y `DATABASE_URL`:
   ```powershell
   $env:DATABASE_URL="postgresql+psycopg://postgres:admin@localhost:5432/ticket_db"
   $env:TEST_DATABASE_URL="postgresql+psycopg://postgres:admin@localhost:5432/ticket_db_test"
   ```

3. Ejecuta toda la suite:
   ```powershell
   pytest -v
   ```

4. Ejecuta solo pruebas unitarias:
   ```powershell
   pytest tests/unit/ -v
   ```

5. Ejecuta con reporte de cobertura:
   ```powershell
   pytest --cov=app --cov-report=term-missing
   ```

**Notas:**
- Las pruebas aíslan la red; las llamadas a OpenAI están simuladas (*mocked*) para no incurrir en costos.
- En PostgreSQL real se espera 1 `xfail` documentado en `tests/integration/test_areas_router.py::test_default_area_is_unique` debido al índice parcial único de área por defecto.
