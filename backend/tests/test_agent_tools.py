"""Narzędzia agenta bez modelu: metadane katalogu, zmiany widoku i izolacja od danych."""

import inspect
import json
from typing import cast

from google.adk.tools.tool_context import ToolContext

from app.agent import SAVED_VIEW_STATE_KEY, VIEW_STATE_KEY, ViewDesignTools
from app.catalog import Catalog
from app.data import Database, ProcedureRunner
from app.models import ViewDefinition, ViewPatch
from app.settings import Settings
from app.validator import ViewValidator
from app.views import SavedViewSummary

CATALOG = Catalog.from_directory(Settings().catalog_dir)


class FakeToolContext:
    """Atrapa kontekstu ADK: narzędzia korzystają tylko ze stanu sesji."""

    def __init__(self, view: ViewDefinition | None = None) -> None:
        self.state: dict[str, object] = {}
        if view is not None:
            self.state[VIEW_STATE_KEY] = view.model_dump(mode="json")


class InMemorySavedViews:
    def __init__(self) -> None:
        self.saved: dict[str, ViewDefinition] = {}

    def save(self, name: str, definition: ViewDefinition) -> SavedViewSummary:
        self.saved[name] = definition
        return SavedViewSummary(id=len(self.saved), name=name)


def make_tools() -> tuple[ViewDesignTools, InMemorySavedViews]:
    saved = InMemorySavedViews()
    return ViewDesignTools(CATALOG, ViewValidator(CATALOG), saved), saved


def context(fake: FakeToolContext) -> ToolContext:
    return cast(ToolContext, fake)


CUSTOMERS_GRID = {
    "id": "customers",
    "type": "grid",
    "title": "Klienci",
    "source": {"name": "app.GetCustomers", "params": {}},
}


def test_tools_have_no_access_to_the_database() -> None:
    annotations = [
        parameter.annotation
        for parameter in inspect.signature(ViewDesignTools.__init__).parameters.values()
    ]

    assert Database not in annotations
    assert ProcedureRunner not in annotations


def test_no_tool_returns_data_rows() -> None:
    tools, _ = make_tools()
    fake = FakeToolContext()
    patch = ViewPatch.model_validate({"upsert_components": [CUSTOMERS_GRID]})

    outputs = [
        tools.list_components(),
        tools.search_datasources("klienci zamówienia"),
        *(tools.get_datasource_schema(source.name) for source in CATALOG.datasources),
        tools.get_current_view(context(fake)),
        tools.apply_view_patch(patch, context(fake)),
        tools.save_view("Klienci", context(fake)),
    ]

    serialized = json.dumps(outputs, ensure_ascii=False)
    assert '"rows"' not in serialized
    # Przykładowa wartość z bazy (nazwa klienta) nie może się pojawić w żadnej odpowiedzi.
    assert "A Bike Store" not in serialized


def test_schema_explains_how_to_link_sources() -> None:
    tools, _ = make_tools()

    schema = tools.get_datasource_schema("app.GetOrdersByCustomer")

    assert schema["name"] == "app.GetOrdersByCustomer"
    assert (
        "parameter CustomerID (Customer.CustomerID) can come from app.GetCustomers.CustomerID"
        in cast(list[str], schema["links"])
    )


def test_search_marks_sheets_and_lists_them_last() -> None:
    tools, _ = make_tools()

    results = cast(list[dict[str, object]], tools.search_datasources("zamówienia")["results"])
    sheet_of = {result["name"]: result["sheet"] for result in results}
    names = list(sheet_of)

    assert sheet_of["app.GetOrdersSheet"] is True
    assert sheet_of["app.GetOrdersByCustomer"] is False
    assert names.index("app.GetOrdersByCustomer") < names.index("app.GetOrdersSheet")


def test_schema_shows_filters_and_where_their_values_come_from() -> None:
    tools, _ = make_tools()

    schema = tools.get_datasource_schema("app.GetOrdersSheet")
    params = cast(list[dict[str, object]], schema["params"])

    assert schema["sheet"] is True
    assert next(param for param in params if param["name"] == "OrderYear")["filter"] is True
    assert "parameter OrderYear (Year.Year) can come from app.GetOrderYears.Year" in cast(
        list[str], schema["links"]
    )


def test_schema_of_unknown_source_returns_error() -> None:
    tools, _ = make_tools()

    assert tools.get_datasource_schema("app.GetInvoices")["status"] == "error"


def test_valid_patch_updates_the_view_in_session_state() -> None:
    tools, _ = make_tools()
    fake = FakeToolContext()

    result = tools.apply_view_patch(
        ViewPatch.model_validate({"title": "Klienci", "upsert_components": [CUSTOMERS_GRID]}),
        context(fake),
    )

    assert result["status"] == "ok"
    view = ViewDefinition.model_validate(fake.state[VIEW_STATE_KEY])
    assert view.title == "Klienci"
    assert view.layout.items == ["customers"]


def test_patch_sent_as_json_text_is_applied() -> None:
    # Słabszy model (Haiku) potrafi wysłać poprawkę jako tekst – ADK przekazuje ją bez zmian.
    tools, _ = make_tools()
    fake = FakeToolContext()
    text = json.dumps({"upsert_components": [CUSTOMERS_GRID]})

    result = tools.apply_view_patch(cast(ViewPatch, text), context(fake))

    assert result["status"] == "ok"
    assert result["components"] == ["customers"]


def test_unreadable_patch_text_returns_an_error_instead_of_crashing() -> None:
    tools, _ = make_tools()
    fake = FakeToolContext()

    result = tools.apply_view_patch(cast(ViewPatch, "{not json"), context(fake))

    assert result["status"] == "error"
    assert VIEW_STATE_KEY not in fake.state


def test_invalid_patch_returns_errors_and_keeps_the_view() -> None:
    tools, _ = make_tools()
    fake = FakeToolContext()
    broken = {**CUSTOMERS_GRID, "source": {"name": "app.GetClients", "params": {}}}

    result = tools.apply_view_patch(
        ViewPatch.model_validate({"upsert_components": [broken]}), context(fake)
    )

    assert result["status"] == "error"
    assert "unknown data source 'app.GetClients'" in str(result["errors"])
    assert VIEW_STATE_KEY not in fake.state


def test_save_view_stores_current_view_and_reports_it_in_state() -> None:
    tools, saved = make_tools()
    view = ViewPatch.model_validate({"upsert_components": [CUSTOMERS_GRID]}).apply_to(
        ViewDefinition()
    )
    fake = FakeToolContext(view)

    result = tools.save_view("Sprzedaż roczna", context(fake))

    assert result["status"] == "ok"
    assert saved.saved["Sprzedaż roczna"] == view
    assert fake.state[SAVED_VIEW_STATE_KEY] == {"id": 1, "name": "Sprzedaż roczna"}


def test_saving_an_empty_board_is_refused() -> None:
    tools, saved = make_tools()

    assert tools.save_view("Pusty", context(FakeToolContext()))["status"] == "error"
    assert saved.saved == {}
