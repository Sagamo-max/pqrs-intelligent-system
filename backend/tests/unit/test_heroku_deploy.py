from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app, configure_static_frontend


def _make_settings(database_url: str) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL=database_url,
        OPENAI_API_KEY="sk-test",
        AI_MODEL_NAME="gpt-6-luna",
        JWT_SECRET_KEY="jwt-secret",
        JWT_REFRESH_SECRET_KEY="refresh-secret",
    )


def test_database_url_normalizes_postgres_schemes():
    assert (
        _make_settings("postgres://user:pass@host:5432/db").DATABASE_URL
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        _make_settings("postgresql://user:pass@host:5432/db").DATABASE_URL
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        _make_settings("  postgresql+psycopg://user:pass@host:5432/db  ").DATABASE_URL
        == "postgresql+psycopg://user:pass@host:5432/db"
    )


def test_root_returns_json_when_static_build_absent():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "Ticket triage API operational",
    }


def test_spa_static_serving_and_reserved_paths(tmp_path: Path):
    static_dir = tmp_path / "static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True)

    index_file = static_dir / "index.html"
    index_file.write_text("<html><body>SPA</body></html>", encoding="utf-8")
    (static_dir / "robots.txt").write_text("User-agent: *", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("top-secret", encoding="utf-8")

    test_app = FastAPI()

    @test_app.get("/")
    def root():
        return FileResponse(index_file)

    configure_static_frontend(test_app, static_dir)
    client = TestClient(test_app)

    assert client.get("/").text == "<html><body>SPA</body></html>"
    assert client.get("/radicar").text == "<html><body>SPA</body></html>"
    assert client.get("/admin/dashboard").text == "<html><body>SPA</body></html>"
    assert client.get("/robots.txt").text == "User-agent: *"
    assert client.get("/assets/app.js").text == "console.log('ok');"

    for not_found in (
        "/api",
        "/api/unknown",
        "/api/v1/no-existe",
        "/health",
    ):
        assert client.get(not_found).status_code == 404

    for fastapi_doc_route in ("/docs", "/redoc", "/openapi.json"):
        doc_resp = client.get(fastapi_doc_route)
        assert doc_resp.status_code == 200
        assert doc_resp.text != "<html><body>SPA</body></html>"

    traversal = client.get("/../secret.txt")
    assert traversal.text != "top-secret"
