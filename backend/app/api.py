"""Aplikacja FastAPI: składanie obiektów i cienkie endpointy.

Uruchomienie (w katalogu backend\\): uv run uvicorn app.api:create_app --factory --port 8000
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.catalog import Catalog
from app.data import Database, ProcedureRunner, QueryResult
from app.errors import CatalogError, DatabaseError, UnknownCatalogItemError
from app.settings import Settings


class ActionRequest(BaseModel):
    params: dict[str, object] = {}


# module-level: fabryka aplikacji wołana przez uvicorn (--factory) i testy
def create_app(settings: Settings | None = None) -> FastAPI:
    """Składa obiekty aplikacji (composition root) i rejestruje endpointy."""
    settings = settings or Settings()  # wartości z .env
    catalog = Catalog.from_directory(settings.catalog_dir)
    database = Database(settings.db_connection_string)
    runner = ProcedureRunner(catalog, database)

    app = FastAPI(title="Mosaic POC")
    _register_error_handlers(app)

    @app.get("/health")
    def health() -> JSONResponse:
        try:
            name = database.current_database()
        except DatabaseError as exc:
            return JSONResponse({"status": "error", "error": exc.category}, status_code=503)
        return JSONResponse({"status": "ok", "database": name})

    @app.get("/catalog")
    def get_catalog() -> Catalog:
        return catalog

    @app.get("/data/{source}")
    def read_data(source: str, request: Request) -> QueryResult:
        # Parametry procedury przychodzą jako parametry adresu (?CustomerID=5).
        return runner.read(source, dict(request.query_params))

    @app.post("/actions/{action}")
    def execute_action(action: str, body: ActionRequest) -> QueryResult:
        return runner.execute(action, body.params)

    return app


# module-level: rejestracja handlerów błędów należy do składania aplikacji, nie do endpointów
def _register_error_handlers(app: FastAPI) -> None:
    """Zamienia wyjątki aplikacji na odpowiedzi HTTP z polem `error`."""

    @app.exception_handler(UnknownCatalogItemError)
    def unknown_item(_: Request, exc: UnknownCatalogItemError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=404)

    @app.exception_handler(CatalogError)
    def catalog_error(_: Request, exc: CatalogError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(DatabaseError)
    def database_error(_: Request, exc: DatabaseError) -> JSONResponse:
        return JSONResponse({"error": exc.category}, status_code=500)
