"""Agregacja wierszy źródła w pamięci: grupowanie i sum / count / min / max.

Agent tylko deklaruje agregację w definicji widoku (`SourceRef.aggregate`); liczy ją backend
po filtrach. Słownik jest celowo wąski – bez średnich, wyrażeń i wskaźników, które zostają
w dedykowanych procedurach.
"""

from collections.abc import Sequence
from typing import Any, cast

from app.catalog import Column, ColumnRole, DataSource, ValueType
from app.models import COUNT_COLUMN, Aggregate, AggregateMeasure

NUMERIC_TYPES = {ValueType.INT, ValueType.DECIMAL}
ORDERED_TYPES = {ValueType.INT, ValueType.DECIMAL, ValueType.DATE}

type Row = dict[str, object]


class Aggregator:
    """Sprawdza agregację względem źródła, opisuje kolumny wyniku i liczy wynik."""

    def errors(self, source: DataSource, aggregate: Aggregate) -> list[str]:
        """Błędy po angielsku (wracają do agenta); pusta lista = agregacja poprawna."""
        errors = [self._group_error(source, name) for name in aggregate.group_by]
        errors += [self._measure_error(source, measure) for measure in aggregate.measures]
        names = [*aggregate.group_by, *(m.output_name for m in aggregate.measures)]
        errors += [
            f"aggregate: result column {name!r} appears twice"
            for name in sorted({n for n in names if names.count(n) > 1})
        ]
        return [error for error in errors if error]

    def result_source(self, source: DataSource, aggregate: Aggregate) -> DataSource:
        """Źródło widziane przez komponent: te same parametry, kolumny wyniku agregacji.

        Wywołujemy tylko dla poprawnej agregacji (po `errors`).
        """
        single = len(aggregate.group_by) == 1
        columns = [self._group_column(source, name, single) for name in aggregate.group_by]
        columns += [self._measure_column(source, measure) for measure in aggregate.measures]
        # model_copy nie sprawdza modelu ponownie – filtry zostają, choć ich kolumn może nie być.
        return source.model_copy(update={"columns": columns})

    def apply(self, source: DataSource, aggregate: Aggregate, rows: Sequence[Row]) -> list[Row]:
        """Grupuje wiersze i liczy miary; kolejność: czas rosnąco, inaczej malejąco po mierze."""
        groups: dict[tuple[object, ...], list[Row]] = {}
        for row in rows:
            groups.setdefault(tuple(row.get(name) for name in aggregate.group_by), []).append(row)
        result = [
            {
                **dict(zip(aggregate.group_by, key, strict=True)),
                **{m.output_name: self._compute(source, m, members) for m in aggregate.measures},
            }
            for key, members in groups.items()
        ]
        return self._sorted(source, aggregate, result)

    def _group_error(self, source: DataSource, name: str) -> str | None:
        column = source.column(name)
        if column is None:
            return f"aggregate: unknown column {name!r} in {source.name}"
        if column.role is ColumnRole.MEASURE:
            return f"aggregate: cannot group by measure {name!r}; group by a non-measure column"
        return None

    def _measure_error(self, source: DataSource, measure: AggregateMeasure) -> str | None:
        label = f"aggregate: {measure.function}"
        if measure.function == "count":
            return f"{label} counts rows and takes no field" if measure.field else None
        if measure.field is None:
            return f"{label} needs a field"
        column = source.column(measure.field)
        if column is None:
            return f"{label}: unknown column {measure.field!r} in {source.name}"
        if measure.function == "sum" and not (
            column.role is ColumnRole.MEASURE and column.summable and column.type in NUMERIC_TYPES
        ):
            return f"{label}: column {measure.field!r} is not a summable measure"
        if measure.function in {"min", "max"} and column.type not in ORDERED_TYPES:
            return f"{label}: column {measure.field!r} is not a number or a date"
        return None

    def _group_column(self, source: DataSource, name: str, single: bool) -> Column:
        column = self._column(source, name)
        # Przy grupowaniu po kilku kolumnach wartość klucza może się w wyniku powtarzać,
        # więc przestaje być kluczem (identyfikatorem wiersza) – zostaje atrybutem.
        if column.role is ColumnRole.KEY and not single:
            return column.model_copy(update={"role": ColumnRole.ATTRIBUTE})
        return column

    def _measure_column(self, source: DataSource, measure: AggregateMeasure) -> Column:
        if measure.function == "count":
            return Column(
                name=COUNT_COLUMN,
                type=ValueType.INT,
                label=source.count_label,
                role=ColumnRole.MEASURE,
                summable=True,
            )
        column = self._column(source, measure.field or "")
        if measure.function == "sum":
            return column
        suffixes = {"min": ("najwcześniej", "min."), "max": ("najpóźniej", "maks.")}
        date_suffix, number_suffix = suffixes[measure.function]
        suffix = date_suffix if column.type is ValueType.DATE else number_suffix
        # Min/max klucza (np. ostatnie zamówienie) to nadal identyfikator – zostaje `refers_to`.
        role = ColumnRole.ATTRIBUTE if column.role is ColumnRole.KEY else column.role
        summable = False if role is ColumnRole.MEASURE else None
        return column.model_copy(
            update={
                "name": measure.output_name,
                "label": f"{column.label} ({suffix})",
                "role": role,
                "summable": summable,
            }
        )

    def _compute(self, source: DataSource, measure: AggregateMeasure, rows: list[Row]) -> object:
        if measure.function == "count":
            return len(rows)
        field = measure.field or ""
        # Any: w kolumnie są liczby albo daty (sprawdzone w errors()), porównywalne między sobą.
        values: list[Any] = [row[field] for row in rows if row.get(field) is not None]
        if measure.function == "min":
            return min(values, default=None)
        if measure.function == "max":
            return max(values, default=None)
        total = sum(values)
        # Kwoty przychodzą jako float – zaokrąglamy, żeby suma nie miała „ogona” 0,0000001.
        return round(total, 2) if self._column(source, field).type is ValueType.DECIMAL else total

    def _sorted(self, source: DataSource, aggregate: Aggregate, rows: list[Row]) -> list[Row]:
        timed = any(self._column(source, name).granularity for name in aggregate.group_by)
        if timed:
            # Oś czasu: rosnąco po kolumnach grupowania (puste na końcu).
            return sorted(
                rows,
                key=lambda row: [(row[n] is None, cast(Any, row[n])) for n in aggregate.group_by],
            )
        first = aggregate.measures[0].output_name
        filled = [row for row in rows if row[first] is not None]
        empty = [row for row in rows if row[first] is None]
        return sorted(filled, key=lambda row: cast(Any, row[first]), reverse=True) + empty

    def _column(self, source: DataSource, name: str) -> Column:
        column = source.column(name)
        assert column is not None, name  # sprawdzone wcześniej w errors()
        return column
