"""Agent projektujący widoki (Google ADK + Claude) i jego narzędzia.

Narzędzia widzą tylko metadane: katalog i definicję widoku. Żadne z nich nie ma dostępu
do odczytu danych z bazy – `ViewDesignTools` nie dostaje `Database` ani `ProcedureRunner`.
"""

from collections.abc import Callable
from typing import Protocol

from anthropic import AsyncAnthropic
from google.adk.agents import LlmAgent
from google.adk.models.anthropic_llm import AnthropicLlm
from google.adk.tools.tool_context import ToolContext
from pydantic import ValidationError

from app.catalog import Action, Catalog, DataSource
from app.errors import CatalogError, DatabaseError
from app.models import ChartComponent, GridComponent, SelectComponent, ViewDefinition, ViewPatch
from app.settings import Settings
from app.validator import ViewValidator
from app.views import SavedViewSummary

VIEW_STATE_KEY = "view"
SAVED_VIEW_STATE_KEY = "saved_view"

COMPONENT_MODELS: dict[str, type[GridComponent | ChartComponent | SelectComponent]] = {
    "grid": GridComponent,
    "chart": ChartComponent,
    "select": SelectComponent,
}

INSTRUCTION = """\
You are the view designer of Mosaic. A business user describes in chat the working window
they need; you build it from ready-made building blocks by editing a declarative view
definition. A deterministic renderer shows the definition on the board with real data.

Rules:
- You never see data, only metadata. Never guess what is in the data. Rely on catalog
  descriptions, column roles and `refers_to` links.
- Use only components, data sources and actions from the catalog. Before using a data
  source or an action, read its schema with `get_datasource_schema`.
- Always call `get_current_view` first: the user may have opened or changed the view.
  Change it only with `apply_view_patch`. Send only what changes: new or replaced
  components, removed ids, and the layout only when the arrangement must change.
  Keep existing components untouched unless the user asks to change them.
- Master-detail: bind a detail parameter to the master's selection,
  {"from": "<master id>", "field": "<column>"}. Match them through `refers_to`
  (for example Customer.CustomerID). Charts and selects can be masters too.
- Prefer a parameter bound to a selection (for example a year `select`) over a
  constant value typed into the definition, unless the user names a fixed value.
- Dedicated sources first: if a source with `sheet: false` can express the request
  (for example orders of one customer -> app.GetOrdersByCustomer), use it. Use a sheet
  (`sheet: true`, a wide general source) only when no dedicated source fits, for example
  orders of a year or the orders that contain a product.
- Filters are parameters with `filter: true`: they keep only the rows whose column of the
  same name equals the value. They are optional, bind like any parameter (to a selection
  or a constant the user named) and can be combined. A sheet shown as a plain list needs
  at least one filter, because without filters only the beginning of the list is shown.
  An aggregated sheet needs no filter: aggregation always uses all matching rows (for
  example totals for all years). Filters are exact matches only:
  no ranges and no text search. The grid's own column filters and sorting are always
  available to the user.
- Aggregation (`source.aggregate`): for summary reports with no dedicated source (for
  example sales per country -> app.GetOrdersSheet grouped by CountryName with sum of
  SubTotal). Group by non-measure columns; functions: sum (only summable measures), count
  (rows, no field), min and max (numbers or dates). Filters apply before grouping. The
  component then sees only the result columns: group columns, sum -> the field name,
  count -> RowCount, min/max -> Min<Field>/Max<Field>. Use those names in grid columns,
  chart category/series and bindings. A chart over a sheet must be aggregated.
  There is no average, ratio, percentage or formula: if the user needs one, say it is not
  available instead of approximating it. Dedicated aggregated sources (for example
  app.GetSalesByMonth with margin %) still come first when they fit.
- "Sales" means net sales: SubTotal for orders, LineTotal for order lines.
- Charts: time -> line or bar-line, comparison -> bar, share of a whole -> pie
  (exactly one measure). Use a right axis for a measure with a different unit
  (for example % next to USD).
- Actions (for example deleting an order) go into a grid's `actions`, with the row
  column bound as {"row": "<column>"}.
- If `apply_view_patch` returns errors, fix them and try again.
- If the user asks for something the catalog cannot do (a map, a data source that does not
  exist, a component type that does not exist), say honestly what is missing and do not
  build a substitute. If the request is ambiguous, ask a short question instead of guessing.
- In grids list readable columns in `columns`: leave out technical id columns (role
  "key", e.g. CustomerID) unless the user asks for them or they are the only identifier.
  Bindings may still use hidden columns - the selected row always has all source columns.
- Give components short Polish titles and lowercase English ids (customers, orders).
- Reply to the user in Polish, briefly (1-3 sentences): what you changed or what is missing.
  Do not repeat the definition in the reply.
"""


class SavedViewStore(Protocol):
    """Zapis widoku pod nazwą (repozytorium widoków); agent nie czyta przez nie danych."""

    def save(self, name: str, definition: ViewDefinition) -> SavedViewSummary: ...


class ViewDesignTools:
    """Narzędzia agenta: przeglądanie katalogu i zmiana bieżącego widoku w stanie sesji."""

    def __init__(
        self, catalog: Catalog, validator: ViewValidator, saved_views: SavedViewStore | None
    ) -> None:
        self._catalog = catalog
        self._validator = validator
        self._saved_views = saved_views

    def all(self) -> list[Callable[..., dict[str, object]]]:
        """Metody przekazywane agentowi jako narzędzia (ADK czyta ich sygnatury i docstringi)."""
        tools: list[Callable[..., dict[str, object]]] = [
            self.list_components,
            self.search_datasources,
            self.get_datasource_schema,
            self.get_current_view,
            self.apply_view_patch,
        ]
        if self._saved_views is not None:
            tools.append(self.save_view)
        return tools

    def list_components(self) -> dict[str, object]:
        """Lists the component types a view can use, with their purpose and JSON schema."""
        return {
            "components": [
                {
                    "type": component.type,
                    "description": component.description,
                    "selection": component.selection,
                    "schema": COMPONENT_MODELS[component.type].model_json_schema(),
                }
                for component in self._catalog.components
            ]
        }

    def search_datasources(self, query: str) -> dict[str, object]:
        """Finds data sources (read procedures) and actions (modifying procedures) by keywords.

        Dedicated sources come first; sheets (wide general sources) come last.

        Args:
            query: Business words, e.g. "orders of a customer" or "sales by month".
        """
        return {
            "results": [
                {
                    "name": spec.name,
                    "kind": "datasource" if isinstance(spec, DataSource) else "action",
                    "sheet": isinstance(spec, DataSource) and spec.sheet,
                    "description": spec.description,
                }
                for spec in self._catalog.search(query)
            ]
        }

    def get_datasource_schema(self, name: str) -> dict[str, object]:
        """Returns the full metadata of a data source or an action: parameters, result columns
        (role, unit, summable), the entity and links to other sources.

        Args:
            name: Data source or action name, e.g. app.GetOrdersByCustomer.
        """
        try:
            spec = self._catalog.procedure(name)
        except CatalogError as exc:
            return {"status": "error", "error": str(exc)}
        return {**spec.model_dump(exclude_none=True), "links": self._links(spec)}

    def get_current_view(self, tool_context: ToolContext) -> dict[str, object]:
        """Returns the view definition currently shown on the user's board."""
        return {"view": self._current_view(tool_context).model_dump(mode="json")}

    def apply_view_patch(self, patch: ViewPatch, tool_context: ToolContext) -> dict[str, object]:
        """Applies a patch to the current view after validating it against the catalog.

        On errors nothing changes and the errors are returned so you can fix the patch.

        Args:
            patch: Components to add or replace (whole components), ids to remove,
                and optionally a new title or layout.
        """
        try:
            view = self._as_patch(patch).apply_to(self._current_view(tool_context))
        except ValidationError as exc:
            return {"status": "error", "errors": [str(exc)]}
        errors = self._validator.validate(view)
        if errors:
            return {"status": "error", "errors": errors}
        tool_context.state[VIEW_STATE_KEY] = view.model_dump(mode="json")
        return {
            "status": "ok",
            "components": [component.id for component in view.components],
            "layout": view.layout.model_dump(mode="json"),
        }

    def save_view(self, name: str, tool_context: ToolContext) -> dict[str, object]:
        """Saves the current view under a name, so it appears in the top menu.

        Saving again with the same name overwrites the earlier version.

        Args:
            name: Name shown in the menu, e.g. "Sprzedaż roczna".
        """
        assert self._saved_views is not None
        view = self._current_view(tool_context)
        if not name.strip():
            return {"status": "error", "error": "the view name is empty"}
        if not view.components:
            return {"status": "error", "error": "the board is empty; nothing to save"}
        try:
            saved = self._saved_views.save(name.strip(), view)
        except DatabaseError as exc:
            # Do agenta trafia tylko kategoria błędu, nigdy treść z bazy.
            return {"status": "error", "error": exc.category}
        tool_context.state[SAVED_VIEW_STATE_KEY] = saved.model_dump()
        return {"status": "ok", **saved.model_dump()}

    def _as_patch(self, patch: object) -> ViewPatch:
        """Poprawka jako model, nawet gdy ADK przekazał surowy argument modelu.

        Gdy argument nie pasuje do schematu (np. model wysłał poprawkę jako tekst JSON),
        ADK zapisuje tylko ostrzeżenie i przekazuje wartość bez zmian. Odczytujemy ją sami;
        błąd (`ValidationError`) wraca do agenta, który poprawia format.
        """
        if isinstance(patch, ViewPatch):
            return patch
        if isinstance(patch, str | bytes):
            return ViewPatch.model_validate_json(patch)
        return ViewPatch.model_validate(patch)

    def _current_view(self, tool_context: ToolContext) -> ViewDefinition:
        stored = tool_context.state.get(VIEW_STATE_KEY)
        return ViewDefinition.model_validate(stored) if stored else ViewDefinition()

    def _links(self, spec: DataSource | Action) -> list[str]:
        """Podpowiedzi powiązań: skąd brać wartości parametrów i co zasilają kolumny."""
        others = [s for s in [*self._catalog.datasources, *self._catalog.actions] if s != spec]
        links = [
            f"parameter {param.name} ({param.refers_to}) can come from {source.name}.{column.name}"
            for param in spec.params
            for source in others
            if isinstance(source, DataSource)
            for column in source.columns
            if param.refers_to and column.refers_to == param.refers_to
        ]
        if isinstance(spec, DataSource):
            links += [
                f"column {column.name} ({column.refers_to}) can feed {other.name}.{param.name}"
                for column in spec.columns
                for other in others
                for param in other.params
                if column.refers_to and param.refers_to == column.refers_to
            ]
        return links


class ViewDesignerAgentFactory:
    """Składa agenta ADK z modelem Claude przez API Anthropic."""

    def __init__(self, settings: Settings, tools: ViewDesignTools) -> None:
        self._settings = settings
        self._tools = tools

    def create(self) -> LlmAgent:
        # Instancja AnthropicLlm z jawnym klientem: goły napis "claude-..." kierowałby do
        # Vertex AI, a klucz z .env nie trafia do zmiennych środowiskowych procesu.
        client = AsyncAnthropic(api_key=self._settings.anthropic_api_key.get_secret_value())
        model = AnthropicLlm(model=self._settings.agent_model, client=client, max_tokens=8192)
        return LlmAgent(
            name="view_designer",
            description="Designs Mosaic views from catalog building blocks.",
            model=model,
            instruction=INSTRUCTION,
            tools=list(self._tools.all()),
        )
