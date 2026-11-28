"""Definicja widoku: komponenty, ich źródła danych, powiązania i układ.

Definicja zawiera tylko odwołania (nazwy źródeł, kolumn, id komponentów), nigdy wartości
z danych. Odpowiednik w TypeScript: frontend/src/types.ts – zmieniamy oba razem.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

COMPONENT_ID_PATTERN = r"^[a-z][A-Za-z0-9_]{0,39}$"


class ViewModel(BaseModel):
    """Wspólna konfiguracja: niemutowalne modele, bez nieznanych pól, JSON z aliasami."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )


class SelectionBinding(ViewModel):
    """Wartość z bieżącego zaznaczenia innego komponentu (master-detail, drill-down)."""

    from_: str = Field(
        alias="from", description="Id of the component whose selected row provides the value"
    )
    field: str = Field(description="Column of the selected row (a column of that source)")


class RowBinding(ViewModel):
    """Wartość z wiersza, na którym użytkownik otworzył menu kontekstowe (tylko w akcjach)."""

    row: str = Field(description="Column of the clicked row")


type Scalar = int | float | str | bool | None
type ParamValue = SelectionBinding | Scalar
type ActionParamValue = RowBinding | SelectionBinding | Scalar


COUNT_COLUMN = "RowCount"


class AggregateMeasure(ViewModel):
    """Jedna wartość liczona w każdej grupie agregacji."""

    function: Literal["sum", "count", "min", "max"] = Field(
        description="sum: only measures with summable=true; count: number of rows (no field); "
        "min/max: numbers or dates"
    )
    field: str | None = Field(
        default=None, description="Source column to aggregate; omit for count"
    )

    @property
    def output_name(self) -> str:
        """Nazwa kolumny wyniku: sum → nazwa pola, count → RowCount, min/max → MinPole/MaxPole."""
        if self.function == "count":
            return COUNT_COLUMN
        if self.function == "sum":
            return self.field or ""
        return f"{self.function.capitalize()}{self.field or ''}"


class Aggregate(ViewModel):
    """Grupowanie wierszy źródła i wartości liczone w każdej grupie (po filtrach)."""

    group_by: list[str] = Field(
        min_length=1, description="Columns to group by (not measures), e.g. ['CountryName']"
    )
    measures: list[AggregateMeasure] = Field(
        min_length=1,
        description="Result columns are named: sum -> the field name (SubTotal), "
        "count -> RowCount, min/max -> Min<Field>/Max<Field> (MinOrderDate)",
    )


class SourceRef(ViewModel):
    """Źródło danych komponentu: procedura z katalogu i wartości jej parametrów."""

    name: str = Field(description="Data source name from the catalog, e.g. app.GetCustomers")
    params: dict[str, ParamValue] = Field(
        default_factory=dict,
        description="Parameter name -> constant or {'from': component id, 'field': column}",
    )
    aggregate: Aggregate | None = Field(
        default=None,
        description="Optional: group the rows and compute sum/count/min/max per group; the "
        "component then sees only the group columns and the computed columns",
    )


class GridAction(ViewModel):
    """Pozycja menu kontekstowego wiersza grida, która uruchamia akcję z katalogu."""

    action: str = Field(description="Action name from the catalog, e.g. app.DeleteOrder")
    label: str = Field(description="Menu item text shown to the user (Polish)")
    params: dict[str, ActionParamValue] = Field(
        default_factory=dict,
        description="Action parameter -> {'row': column of the clicked row}, binding or constant",
    )


class BaseComponent(ViewModel):
    id: str = Field(pattern=COMPONENT_ID_PATTERN, description="Unique id, e.g. customers")
    title: str | None = Field(default=None, description="Header shown above the component")
    source: SourceRef


class GridComponent(BaseComponent):
    """Tabela: sortowanie, filtrowanie i zaznaczanie wiersza są zawsze włączone."""

    type: Literal["grid"] = "grid"
    columns: list[str] | None = Field(
        default=None, description="Columns to show, in order; omit to show all source columns"
    )
    actions: list[GridAction] = Field(default_factory=list)


class ChartSeries(ViewModel):
    field: str = Field(description="Measure column")
    kind: Literal["bar", "line"] | None = Field(
        default=None, description="Required for bar-line charts: draw as bar or line"
    )
    axis: Literal["left", "right"] = Field(
        default="left", description="Y axis; use right for a measure with a different unit"
    )


class ChartComponent(BaseComponent):
    """Wykres: kategoria (oś X albo wycinki) i serie z kolumn miar."""

    type: Literal["chart"] = "chart"
    chart_type: Literal["bar", "line", "bar-line", "pie"]
    category: str = Field(description="Dimension column for the X axis or pie slices")
    series: list[ChartSeries] = Field(min_length=1)


class SelectComponent(BaseComponent):
    """Lista wyboru jednej pozycji ze źródła; domyślnie wybrana jest pierwsza."""

    type: Literal["select"] = "select"
    value_field: str = Field(description="Column identifying the option (its selection row)")
    label_field: str | None = Field(default=None, description="Column shown as the option text")


type Component = Annotated[
    GridComponent | ChartComponent | SelectComponent, Field(discriminator="type")
]


class Layout(ViewModel):
    """Układ: komponenty (po id) i zagnieżdżone układy, w kolumnie albo w wierszu."""

    direction: Literal["column", "row"] = "column"
    items: list[str | Layout] = Field(default_factory=list)

    def component_ids(self) -> list[str]:
        """Wszystkie id komponentów w układzie (także zagnieżdżonych), z powtórzeniami."""
        ids: list[str] = []
        for item in self.items:
            ids.extend([item] if isinstance(item, str) else item.component_ids())
        return ids

    def without(self, removed: set[str]) -> Layout:
        """Ten sam układ bez wskazanych komponentów i bez pustych podukładów."""
        items: list[str | Layout] = []
        for item in self.items:
            if isinstance(item, str):
                if item not in removed:
                    items.append(item)
                continue
            nested = item.without(removed)
            if nested.items:
                items.append(nested)
        return self.model_copy(update={"items": items})


class ViewDefinition(ViewModel):
    """Cały widok na tablicy."""

    title: str = "Nowy widok"
    layout: Layout = Field(default_factory=Layout)
    components: list[Component] = Field(default_factory=list)

    def with_complete_layout(self) -> ViewDefinition:
        """Usuwa z układu nieistniejące komponenty i dopisuje brakujące na końcu kolumny.

        Dzięki temu prośba „dodaj pod spodem” nie wymaga od agenta przebudowy układu.
        """
        ids = [component.id for component in self.components]
        in_layout = self.layout.component_ids()
        layout = self.layout.without(set(in_layout) - set(ids))
        missing = [component_id for component_id in ids if component_id not in in_layout]
        if not missing:
            return self.model_copy(update={"layout": layout})
        if layout.direction == "column":
            layout = layout.model_copy(update={"items": [*layout.items, *missing]})
        else:
            layout = Layout(direction="column", items=[layout, *missing])
        return self.model_copy(update={"layout": layout})


class ViewPatch(ViewModel):
    """Poprawka do bieżącego widoku – to, co agent przekazuje w `apply_view_patch`."""

    title: str | None = Field(default=None, description="New view title, if it changes")
    upsert_components: list[Component] = Field(
        default_factory=list,
        description="Components to add, or to replace entirely when the id already exists",
    )
    remove_components: list[str] = Field(
        default_factory=list, description="Ids of components to remove"
    )
    layout: Layout | None = Field(
        default=None,
        description="New layout; omit to keep the current one (new components go to the end)",
    )

    def apply_to(self, view: ViewDefinition) -> ViewDefinition:
        """Nowy widok po zastosowaniu poprawki (wejściowy widok się nie zmienia)."""
        replaced = {component.id: component for component in self.upsert_components}
        removed = set(self.remove_components)
        components = [
            replaced.pop(component.id, component)
            for component in view.components
            if component.id not in removed
        ]
        components += [c for c in replaced.values() if c.id not in removed]
        patched = ViewDefinition(
            title=self.title or view.title,
            layout=self.layout or view.layout,
            components=components,
        )
        return patched.with_complete_layout()
