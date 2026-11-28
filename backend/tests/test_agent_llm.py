"""Scenariusze demo przez prawdziwego agenta (Claude). Uruchamiane ręcznie: uv run pytest -m llm.

Sprawdzamy strukturę wyniku (jakie komponenty, źródła i powiązania), a nie dokładne
odpowiedzi – model nie odpowiada w 100% powtarzalnie.
"""

import asyncio
import uuid

import pytest

from app.agent import ViewDesignerAgentFactory, ViewDesignTools
from app.catalog import Catalog
from app.chat import ChatEvent, ChatService
from app.models import (
    ChartComponent,
    GridComponent,
    SelectComponent,
    SelectionBinding,
    ViewDefinition,
)
from app.settings import Settings
from app.validator import ViewValidator

from .test_agent_tools import InMemorySavedViews

pytestmark = pytest.mark.llm


class Conversation:
    """Rozmowa z agentem w jednej sesji; pamięta bieżący widok jak frontend."""

    def __init__(self) -> None:
        settings = Settings()
        catalog = Catalog.from_directory(settings.catalog_dir)
        self.saved = InMemorySavedViews()
        tools = ViewDesignTools(catalog, ViewValidator(catalog), self.saved)
        self._chat = ChatService(ViewDesignerAgentFactory(settings, tools).create())
        self._session_id = str(uuid.uuid4())
        self.view: ViewDefinition | None = None

    def say(self, message: str) -> list[ChatEvent]:
        events = asyncio.run(self._collect(message))
        for event in events:
            if event.type == "view":
                self.view = event.view
        assert not [event for event in events if event.type == "error"], events
        return events

    async def _collect(self, message: str) -> list[ChatEvent]:
        return [event async for event in self._chat.send(self._session_id, message, self.view)]

    def current(self) -> ViewDefinition:
        assert self.view is not None, "agent did not create a view"
        return self.view


def grids_by_source(view: ViewDefinition) -> dict[str, GridComponent]:
    return {c.source.name: c for c in view.components if isinstance(c, GridComponent)}


def binding(component: GridComponent | ChartComponent, param: str) -> SelectionBinding:
    value = component.source.params[param]
    assert isinstance(value, SelectionBinding), value
    return value


def test_master_detail_iteration_and_delete_action() -> None:
    conversation = Conversation()

    # A. Master-detail
    conversation.say(
        "Potrzebuję dwóch list: na górze wszyscy klienci, na dole zamówienia wybranego "
        "klienta. Chcę sortować i filtrować."
    )
    view_a = conversation.current()
    grids = grids_by_source(view_a)
    assert set(grids) == {"app.GetCustomers", "app.GetOrdersByCustomer"}
    customers = grids["app.GetCustomers"]
    orders_binding = binding(grids["app.GetOrdersByCustomer"], "CustomerID")
    assert (orders_binding.from_, orders_binding.field) == (customers.id, "CustomerID")

    # B. Iteracja: trzeci grid, istniejące komponenty bez zmian
    conversation.say("Dodaj pod spodem pozycje zaznaczonego zamówienia z nazwą produktu.")
    view_b = conversation.current()
    grids = grids_by_source(view_b)
    assert "app.GetOrderLines" in grids
    orders = grids["app.GetOrdersByCustomer"]
    lines_binding = binding(grids["app.GetOrderLines"], "SalesOrderID")
    assert (lines_binding.from_, lines_binding.field) == (orders.id, "SalesOrderID")
    assert view_b.components[: len(view_a.components)] == view_a.components
    assert view_b.layout.component_ids()[-1] == grids["app.GetOrderLines"].id

    # C. Akcja usuwania w gridzie zamówień
    conversation.say("Chcę móc usuwać zamówienia.")
    orders = grids_by_source(conversation.current())["app.GetOrdersByCustomer"]
    assert [action.action for action in orders.actions] == ["app.DeleteOrder"]
    assert orders.actions[0].model_dump()["params"] == {"SalesOrderID": {"row": "SalesOrderID"}}


def test_orders_of_a_year_use_the_sheet_filter() -> None:
    conversation = Conversation()

    # H. Płachta zamówień z filtrem roku; pozycje z dedykowanej procedury
    conversation.say(
        "Potrzebuję widoku master-detail: na górze combobox z latami, pod nim zamówienia z "
        "wybranego roku, a na dole pozycje klikniętego zamówienia."
    )
    view = conversation.current()
    grids = grids_by_source(view)
    assert set(grids) == {"app.GetOrdersSheet", "app.GetOrderLines"}
    year = binding(grids["app.GetOrdersSheet"], "OrderYear")
    select = next(c for c in view.components if c.id == year.from_)
    assert isinstance(select, SelectComponent)
    assert (select.source.name, year.field) == ("app.GetOrderYears", "Year")
    lines = binding(grids["app.GetOrderLines"], "SalesOrderID")
    assert (lines.from_, lines.field) == (grids["app.GetOrdersSheet"].id, "SalesOrderID")


def test_orders_containing_a_product_use_the_lines_sheet() -> None:
    conversation = Conversation()

    # I. Produkt → zamówienia, na których występuje (płachta pozycji z filtrem produktu)
    conversation.say(
        "Pokaż listę produktów, a pod nią zamówienia, na których występuje zaznaczony produkt."
    )
    grids = grids_by_source(conversation.current())
    assert set(grids) == {"app.GetProducts", "app.GetOrderLinesSheet"}
    product = binding(grids["app.GetOrderLinesSheet"], "ProductID")
    assert (product.from_, product.field) == (grids["app.GetProducts"].id, "ProductID")


def test_constant_filter_and_dedicated_source_preferred_over_sheet() -> None:
    conversation = Conversation()

    # J. Filtr stały na liście klientów; zamówienia z dedykowanej procedury, nie z płachty
    conversation.say("Pokaż klientów z Francji, a pod spodem zamówienia zaznaczonego klienta.")
    grids = grids_by_source(conversation.current())
    assert set(grids) == {"app.GetCustomers", "app.GetOrdersByCustomer"}
    customer_filter = grids["app.GetCustomers"].source.params
    assert customer_filter in ({"CountryCode": "FR"}, {"Territory": "France"})
    orders = binding(grids["app.GetOrdersByCustomer"], "CustomerID")
    assert (orders.from_, orders.field) == (grids["app.GetCustomers"].id, "CustomerID")


def test_charts_drill_down_save_and_missing_block() -> None:
    conversation = Conversation()

    # D. Wykresy: słupki z linią marży (dwie osie) + kołowy, rok do wyboru
    conversation.say(
        "Pokaż sprzedaż miesięczną w wybranym roku jako słupki z linią marży, a obok udział "
        "kategorii produktów na wykresie kołowym."
    )
    view = conversation.current()
    charts = {c.source.name: c for c in view.components if isinstance(c, ChartComponent)}
    monthly = charts["app.GetSalesByMonth"]
    assert monthly.chart_type == "bar-line"
    assert {s.kind for s in monthly.series} == {"bar", "line"}
    assert any(s.axis == "right" for s in monthly.series)
    pie = charts["app.GetSalesByCategory"]
    assert pie.chart_type == "pie"
    year = binding(monthly, "Year")
    assert isinstance(next(c for c in view.components if c.id == year.from_), SelectComponent)

    # E. Drill-down: wykres kołowy jako master dla grida produktów
    conversation.say("Po kliknięciu kategorii na wykresie pokaż produkty z tej kategorii.")
    products = grids_by_source(conversation.current())["app.GetProducts"]
    category = binding(products, "CategoryID")
    assert (category.from_, category.field) == (pie.id, "CategoryID")

    # F. Zapis widoku pod nazwą
    events = conversation.say("Zapisz to jako »Sprzedaż roczna«.")
    assert [event.saved for event in events if event.type == "saved"] == [
        {"id": 1, "name": "Sprzedaż roczna"}
    ]
    assert conversation.saved.saved["Sprzedaż roczna"] == conversation.current()

    # G. Brak klocka: mapa – widok się nie zmienia, agent mówi, czego brakuje
    before = conversation.current()
    events = conversation.say("Pokaż klientów na mapie.")
    assert conversation.current() == before
    reply = "".join(event.text or "" for event in events if event.type == "text").lower()
    assert "map" in reply
