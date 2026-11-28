"""Aplikacja FastAPI: cienkie endpointy nad obiektami złożonymi w `Services`.

Uruchomienie (w katalogu backend\\): uv run uvicorn app.api:create_app --factory --port 8000
"""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, StringConstraints, ValidationError

from app.bootstrap import Services
from app.catalog import Catalog
from app.chat import ChatEvent, ChatService
from app.data import QueryResult
from app.errors import (
    CatalogError,
    DatabaseError,
    InvalidViewError,
    UnknownCatalogItemError,
    ViewNotFoundError,
)
from app.models import Aggregate, ViewDefinition
from app.settings import Settings
from app.views import SavedView, SavedViewSummary

# Parametr adresu /data z agregacją (JSON); podkreślnik odróżnia go od parametrów procedur.
AGGREGATE_PARAM = "_aggregate"


class ActionRequest(BaseModel):
    params: dict[str, object] = {}


class SaveViewRequest(BaseModel):
    # Spacje na brzegach usuwane przed sprawdzeniem długości – sama spacja to pusta nazwa.
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    definition: ViewDefinition


class ChatRequest(BaseModel):
    session_id: str
    message: str
    # Widok, który użytkownik ma teraz na tablicy (None = pusta tablica).
    view: ViewDefinition | None = None


# module-level: fabryka aplikacji wołana przez uvicorn (--factory) i testy
def create_app(settings: Settings | None = None) -> FastAPI:
    """Składa obiekty aplikacji i rejestruje endpointy."""
    services = Services.from_settings(settings or Settings())  # wartości z .env
    chat = ChatService(services.create_agent())

    app = FastAPI(title="Mosaic POC")
    _register_error_handlers(app)

    @app.get("/health")
    def health() -> JSONResponse:
        try:
            name = services.database.current_database()
        except DatabaseError as exc:
            return JSONResponse({"status": "error", "error": exc.category}, status_code=503)
        return JSONResponse({"status": "ok", "database": name})

    @app.get("/catalog")
    def get_catalog() -> Catalog:
        return services.catalog

    @app.get("/data/{source}")
    def read_data(source: str, request: Request) -> QueryResult:
        # Parametry procedury przychodzą jako parametry adresu (?CustomerID=5), a agregacja
        # jako JSON w zarezerwowanym parametrze _aggregate.
        params: dict[str, object] = dict(request.query_params)
        raw_aggregate = str(params.pop(AGGREGATE_PARAM, ""))
        try:
            aggregate = Aggregate.model_validate_json(raw_aggregate) if raw_aggregate else None
        except ValidationError as exc:
            raise CatalogError(f"invalid aggregate: {exc.errors(include_url=False)}") from exc
        return services.runner.read(source, params, aggregate)

    @app.post("/actions/{action}")
    def execute_action(action: str, body: ActionRequest) -> QueryResult:
        return services.runner.execute(action, body.params)

    @app.get("/views")
    def list_views() -> list[SavedViewSummary]:
        return services.saved_views.list()

    @app.get("/views/{view_id}")
    def get_view(view_id: int) -> SavedView:
        return services.saved_views.get(view_id)

    @app.post("/views")
    def save_view(body: SaveViewRequest) -> SavedViewSummary:
        errors = services.validator.validate(body.definition)
        if errors:
            raise InvalidViewError(errors)
        return services.saved_views.save(body.name, body.definition)

    @app.delete("/views/{view_id}", status_code=204)
    def delete_view(view_id: int) -> None:
        services.saved_views.delete(view_id)

    @app.post("/chat")
    def send_chat(body: ChatRequest) -> StreamingResponse:
        # Odpowiedź agenta jako strumień SSE: każde zdarzenie to linia "data: {json}".
        events = chat.send(body.session_id, body.message, body.view)
        return StreamingResponse(_as_sse(events), media_type="text/event-stream")

    return app


# module-level: zamiana strumienia zdarzeń na format SSE, używana tylko przez endpoint czatu
async def _as_sse(events: AsyncIterator[ChatEvent]) -> AsyncIterator[str]:
    try:
        async for event in events:
            yield f"data: {event.model_dump_json(exclude_none=True)}\n\n"
    except Exception as exc:  # noqa: BLE001 - błąd agenta ma trafić do czatu, nie zerwać strumień
        error = ChatEvent(type="error", text=f"{type(exc).__name__}: {exc}")
        yield f"data: {error.model_dump_json(exclude_none=True)}\n\n"
        yield f"data: {ChatEvent(type='done').model_dump_json(exclude_none=True)}\n\n"


# module-level: rejestracja handlerów błędów należy do składania aplikacji, nie do endpointów
def _register_error_handlers(app: FastAPI) -> None:
    """Zamienia wyjątki aplikacji na odpowiedzi HTTP z polem `error`."""

    @app.exception_handler(UnknownCatalogItemError)
    def unknown_item(_: Request, exc: UnknownCatalogItemError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=404)

    @app.exception_handler(ViewNotFoundError)
    def view_not_found(_: Request, exc: ViewNotFoundError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=404)

    @app.exception_handler(InvalidViewError)
    def invalid_view(_: Request, exc: InvalidViewError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(CatalogError)
    def catalog_error(_: Request, exc: CatalogError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(DatabaseError)
    def database_error(_: Request, exc: DatabaseError) -> JSONResponse:
        return JSONResponse({"error": exc.category}, status_code=500)
