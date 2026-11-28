"""Walidacja definicji widoku względem katalogu (ponad schematem Pydantic).

Błędy są po angielsku i konkretne, bo wracają do agenta, który ma je sam poprawić.
"""

from collections import Counter
from collections.abc import Mapping

from app.aggregation import Aggregator
from app.catalog import Catalog, ColumnRole, DataSource, Parameter, ValueType
from app.errors import CatalogError
from app.models import (
    ChartComponent,
    Component,
    GridComponent,
    RowBinding,
    SelectComponent,
    SelectionBinding,
    ViewDefinition,
)

NUMERIC_TYPES = {ValueType.INT, ValueType.DECIMAL}


class ViewValidator:
    """Sprawdza źródła, parametry, kolumny, powiązania, akcje i układ widoku."""

    def __init__(self, catalog: Catalog) -> None:
        self._catalog = catalog
        self._aggregator = Aggregator()

    def validate(self, view: ViewDefinition) -> list[str]:
        """Lista błędów; pusta lista oznacza poprawny widok."""
        errors = self._duplicate_ids(view)
        sources = self._known_sources(view, errors)
        for component in view.components:
            errors += self._component_errors(component, view, sources)
        errors += self._cycle_errors(view)
        errors += self._layout_errors(view)
        return errors

    def _duplicate_ids(self, view: ViewDefinition) -> list[str]:
        counts = Counter(component.id for component in view.components)
        return [f"component id {cid!r} is used {n} times" for cid, n in counts.items() if n > 1]

    def _known_sources(self, view: ViewDefinition, errors: list[str]) -> dict[str, DataSource]:
        """Źródła komponentów, które istnieją w katalogu (id komponentu → źródło).

        Dla komponentu z agregacją to źródło z kolumnami wyniku agregacji – dzięki temu
        kolumny gridów, wykresów i powiązań są sprawdzane względem tego, co komponent widzi.
        Komponent z błędną agregacją pomijamy w dalszych sprawdzeniach (błąd jest zgłoszony).
        """
        sources: dict[str, DataSource] = {}
        available = [source.name for source in self._catalog.datasources]
        for component in view.components:
            ref = component.source
            if not self._catalog.has_datasource(ref.name):
                errors.append(
                    f"component {component.id!r}: unknown data source "
                    f"{ref.name!r}; available: {available}"
                )
                continue
            source = self._catalog.datasource(ref.name)
            if ref.aggregate is None:
                sources[component.id] = source
                continue
            aggregate_errors = self._aggregator.errors(source, ref.aggregate)
            errors += [f"component {component.id!r}: {error}" for error in aggregate_errors]
            if not aggregate_errors:
                sources[component.id] = self._aggregator.result_source(source, ref.aggregate)
        return sources

    def _component_errors(
        self, component: Component, view: ViewDefinition, sources: dict[str, DataSource]
    ) -> list[str]:
        source = sources.get(component.id)
        if source is None:
            return []
        prefix = f"component {component.id!r}"
        errors = self._param_errors(
            prefix, source.params, component.source.params, component.id, view, sources
        )
        aggregated = component.source.aggregate is not None
        match component:
            case GridComponent():
                if aggregated and component.actions:
                    # Wiersz podsumowania to grupa, nie rekord – akcja trafiłaby w przypadkowy.
                    errors.append(f"{prefix}: an aggregated grid cannot have row actions")
                errors += self._grid_errors(prefix, component, source, view, sources)
            case ChartComponent():
                if source.sheet and not aggregated:
                    errors.append(
                        f"{prefix}: a chart over the sheet {source.name} must be aggregated"
                    )
                errors += self._chart_errors(prefix, component, source)
            case SelectComponent():
                errors += self._select_errors(prefix, component, source)
        return errors

    def _param_errors(
        self,
        prefix: str,
        declared: list[Parameter],
        values: Mapping[str, object],
        own_id: str,
        view: ViewDefinition,
        sources: dict[str, DataSource],
        row_source: DataSource | None = None,
    ) -> list[str]:
        """Parametry: tylko zadeklarowane, wymagane podane, typy i powiązania poprawne."""
        by_name = {param.name: param for param in declared}
        errors = [
            f"{prefix}: unknown parameter {name!r}; declared: {sorted(by_name)}"
            for name in values
            if name not in by_name
        ]
        for param in declared:
            value = values.get(param.name)
            if value is None:
                if param.required:
                    errors.append(f"{prefix}: missing required parameter {param.name!r}")
                continue
            error = self._value_error(param, value, own_id, view, sources, row_source)
            if error:
                errors.append(f"{prefix}: parameter {param.name!r}: {error}")
        return errors

    def _value_error(
        self,
        param: Parameter,
        value: object,
        own_id: str,
        view: ViewDefinition,
        sources: dict[str, DataSource],
        row_source: DataSource | None,
    ) -> str | None:
        match value:
            case SelectionBinding():
                return self._selection_error(param, value, own_id, view, sources)
            case RowBinding():
                if row_source is None:
                    return "'row' bindings are allowed only in grid actions"
                return self._column_type_error(param, row_source, value.row)
            case _:
                try:
                    param.type.convert(value)
                except CatalogError as exc:
                    return str(exc)
                return None

    def _selection_error(
        self,
        param: Parameter,
        binding: SelectionBinding,
        own_id: str,
        view: ViewDefinition,
        sources: dict[str, DataSource],
    ) -> str | None:
        ids = [component.id for component in view.components]
        if binding.from_ == own_id:
            return "a component cannot depend on its own selection"
        if binding.from_ not in ids:
            return f"refers to unknown component {binding.from_!r}; components: {ids}"
        master = sources.get(binding.from_)
        if master is None:
            return None  # błąd nieznanego źródła mastera jest zgłoszony osobno
        return self._column_type_error(param, master, binding.field)

    def _column_type_error(self, param: Parameter, source: DataSource, name: str) -> str | None:
        column = source.column(name)
        if column is None:
            return f"unknown column {name!r} in {source.name}; available: {source.column_names}"
        if column.type is not param.type:
            return (
                f"column {name!r} has type {column.type.value}, "
                f"but the parameter needs {param.type.value}"
            )
        return None

    def _grid_errors(
        self,
        prefix: str,
        grid: GridComponent,
        source: DataSource,
        view: ViewDefinition,
        sources: dict[str, DataSource],
    ) -> list[str]:
        errors = [
            self._unknown_column(prefix, source, name)
            for name in grid.columns or []
            if source.column(name) is None
        ]
        for grid_action in grid.actions:
            action_prefix = f"{prefix}: action {grid_action.action!r}"
            try:
                action = self._catalog.action(grid_action.action)
            except CatalogError as exc:
                errors.append(f"{prefix}: {exc}")
                continue
            errors += self._param_errors(
                action_prefix,
                action.params,
                grid_action.params,
                grid.id,
                view,
                sources,
                row_source=source,
            )
        return errors

    def _chart_errors(self, prefix: str, chart: ChartComponent, source: DataSource) -> list[str]:
        errors = []
        if source.column(chart.category) is None:
            errors.append(self._unknown_column(prefix, source, chart.category))
        for series in chart.series:
            column = source.column(series.field)
            if column is None:
                errors.append(self._unknown_column(prefix, source, series.field))
            elif column.role is not ColumnRole.MEASURE or column.type not in NUMERIC_TYPES:
                errors.append(f"{prefix}: series {series.field!r} is not a numeric measure")
            if chart.chart_type == "bar-line" and series.kind is None:
                errors.append(f"{prefix}: series {series.field!r} needs kind 'bar' or 'line'")
        if chart.chart_type == "pie" and len(chart.series) != 1:
            errors.append(f"{prefix}: a pie chart needs exactly one series")
        return errors

    def _select_errors(self, prefix: str, select: SelectComponent, source: DataSource) -> list[str]:
        fields = [select.value_field, select.label_field]
        return [
            self._unknown_column(prefix, source, name)
            for name in fields
            if name is not None and source.column(name) is None
        ]

    def _unknown_column(self, prefix: str, source: DataSource, name: str) -> str:
        return (
            f"{prefix}: unknown column {name!r} in {source.name}; available: {source.column_names}"
        )

    def _cycle_errors(self, view: ViewDefinition) -> list[str]:
        """Komponenty nie mogą zależeć od siebie w kółko (A → B → A)."""
        depends_on = {component.id: self._masters(component) for component in view.components}
        visiting: set[str] = set()
        done: set[str] = set()

        def has_cycle(component_id: str) -> bool:
            if component_id in visiting:
                return True
            if component_id in done:
                return False
            visiting.add(component_id)
            cyclic = any(has_cycle(master) for master in depends_on.get(component_id, set()))
            visiting.discard(component_id)
            done.add(component_id)
            return cyclic

        cyclic_ids = [cid for cid in depends_on if has_cycle(cid)]
        if not cyclic_ids:
            return []
        return [f"components {cyclic_ids} depend on each other in a cycle"]

    def _masters(self, component: Component) -> set[str]:
        values: list[object] = list(component.source.params.values())
        if isinstance(component, GridComponent):
            values += [v for action in component.actions for v in action.params.values()]
        return {value.from_ for value in values if isinstance(value, SelectionBinding)}

    def _layout_errors(self, view: ViewDefinition) -> list[str]:
        ids = [component.id for component in view.components]
        counts = Counter(view.layout.component_ids())
        errors = [f"layout refers to unknown component {cid!r}" for cid in counts if cid not in ids]
        errors += [
            f"layout lists component {cid!r} {n} times" for cid, n in counts.items() if n > 1
        ]
        # Renderer rysuje tylko to, co jest w układzie – komponent spoza układu byłby niewidoczny.
        errors += [
            f"component {cid!r} is not placed in the layout" for cid in ids if cid not in counts
        ]
        return errors
