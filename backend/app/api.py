"""Aplikacja FastAPI: składanie obiektów i cienkie endpointy.

Uruchomienie (w katalogu backend\\): uv run uvicorn app.api:create_app --factory --port 8000
"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.data import Database
from app.errors import DatabaseError
from app.settings import Settings


# module-level: fabryka aplikacji wołana przez uvicorn (--factory) i testy
def create_app(settings: Settings | None = None) -> FastAPI:
    """Składa obiekty aplikacji (composition root) i rejestruje endpointy."""
    settings = settings or Settings()  # wartości z .env
    database = Database(settings.db_connection_string)

    app = FastAPI(title="Mosaic POC")

    @app.get("/health")
    def health() -> JSONResponse:
        try:
            name = database.current_database()
        except DatabaseError as exc:
            return JSONResponse({"status": "error", "error": exc.category}, status_code=503)
        return JSONResponse({"status": "ok", "database": name})

    return app
