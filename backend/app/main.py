import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.routers import alert as alert_router
from app.routers import area as area_router
from app.routers import audit as audit_router
from app.routers import auth as auth_router
from app.routers import dashboard as dashboard_router
from app.routers import health
from app.routers import stats as stats_router
from app.routers import ticket

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
RESERVED_PATHS = {"health", "docs", "redoc", "openapi.json"}


def get_cors_origins() -> list[str]:
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000")
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


app = FastAPI(title=settings.PROJECT_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(health.router)

# Orden crítico: rutas estáticas (/pqrs/stats, /pqrs/alerts) y sub-rutas de auditoría
# deben registrarse ANTES de ticket.router para evitar colisión con GET /pqrs/{ticket_id}.
for prefix in (settings.API_V1_STR, "/api"):
    app.include_router(stats_router.router, prefix=prefix)
    app.include_router(alert_router.router, prefix=prefix)
    app.include_router(audit_router.router, prefix=prefix)
    app.include_router(area_router.router, prefix=prefix)
    app.include_router(dashboard_router.router, prefix=prefix)
    app.include_router(ticket.router, prefix=prefix)


@app.get("/")
def read_root():
    static_index = STATIC_DIR / "index.html"
    if static_index.is_file():
        return FileResponse(static_index)
    return {"status": "ok", "message": "Ticket triage API operational"}


def configure_static_frontend(target_app: FastAPI, static_dir: Path) -> None:
    """Mount compiled SPA assets and catch-all route when static build exists."""
    assets_dir = static_dir / "assets"
    if assets_dir.is_dir():
        target_app.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="assets",
        )

    if static_dir.is_dir():
        static_root = static_dir.resolve()
        static_index = static_root / "index.html"

        @target_app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            normalized = full_path.lstrip("/")
            if (
                normalized == "api"
                or normalized.startswith("api/")
                or normalized in RESERVED_PATHS
            ):
                raise HTTPException(status_code=404, detail="Not Found")

            if normalized:
                candidate = (static_root / normalized).resolve()
                if candidate.is_file() and static_root in candidate.parents:
                    return FileResponse(candidate)

            if static_index.is_file():
                return FileResponse(static_index)

            raise HTTPException(status_code=404, detail="Not Found")


configure_static_frontend(app, STATIC_DIR)
