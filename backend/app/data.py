"""Dostęp do SQL Servera. Jedyny moduł, który importuje pyodbc."""

import datetime as dt
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from decimal import Decimal

import pyodbc
from pydantic import BaseModel, ConfigDict

from app.aggregation import Aggregator
from app.catalog import Catalog, Column, DataSource
from app.errors import CatalogError, DatabaseError
from app.models import Aggregate


class QueryResult(BaseModel):
    """Wynik procedury: nazwy kolumn i wiersze (kolumna → wartość).

    `total_rows` to liczba wierszy przed przycięciem do limitu – większa niż `len(rows)`,
    gdy odpowiedź pokazuje tylko początek listy. `column_info` opisuje kolumny wyniku
    agregacji (których nie ma w katalogu); bez agregacji frontend bierze opis z katalogu.
    """

    model_config = ConfigDict(frozen=True)

    columns: list[str]
    rows: list[dict[str, object]]
    total_rows: int
    column_info: list[Column] | None = None


class Database:
    """Otwiera połączenia z bazą AdventureWorksPOC i zamienia błędy pyodbc na kategorie."""

    def __init__(self, connection_string: str) -> None:
        self._connection_string = connection_string

    @contextmanager
    def connection(self) -> Iterator[pyodbc.Connection]:
        """Połączenie na czas jednej operacji; błędy bazy zamienia na `DatabaseError`."""
        try:
            connection = pyodbc.connect(self._connection_string, timeout=5)
        except pyodbc.Error as exc:
            raise DatabaseError("connection_failed") from exc
        try:
            yield connection
            connection.commit()
        except pyodbc.Error as exc:
            connection.rollback()
            raise DatabaseError(self._category(exc)) from exc
        finally:
            connection.close()

    def current_database(self) -> str:
        """Nazwa bazy, do której prowadzi connection string (health check)."""
        with self.connection() as connection:
            row = connection.cursor().execute("SELECT DB_NAME()").fetchone()
        return str(row[0]) if row else ""

    def execute_procedure(self, name: str, params: dict[str, object]) -> QueryResult:
        """Wywołuje procedurę z nazwanymi parametrami i zwraca jej pierwszy zestaw wyników.

        Nazwy procedury i parametrów pochodzą wyłącznie z katalogu (nigdy z żądania),
        a wartości idą jako parametry zapytania – stąd składanie tekstu EXEC jest bezpieczne.
        """
        assignments = ", ".join(f"@{param} = ?" for param in params)
        statement = f"EXEC {name} {assignments}".strip()
        with self.connection() as connection:
            cursor = connection.cursor().execute(statement, *params.values())
            if cursor.description is None:
                return QueryResult(columns=[], rows=[], total_rows=0)
            columns = [column[0] for column in cursor.description]
            rows = [
                {
                    column: self._display_value(value)
                    for column, value in zip(columns, row, strict=True)
                }
                for row in cursor.fetchall()
            ]
        return QueryResult(columns=columns, rows=rows, total_rows=len(rows))

    def _display_value(self, value: object) -> object:
        # Wiersze trafiają tylko do wyświetlenia w przeglądarce, gdzie kwoty są liczbami JS;
        # Decimal w JSON-ie byłby tekstem, więc zamieniamy go na float.
        return float(value) if isinstance(value, Decimal) else value

    def _category(self, error: pyodbc.Error) -> str:
        # SQLSTATE jest w pierwszym argumencie; treść komunikatu pomijamy celowo.
        sqlstate = str(error.args[0]) if error.args else ""
        if sqlstate.startswith("23"):
            return "constraint_violation"
        if sqlstate.startswith("42"):
            return "invalid_statement"
        if sqlstate.startswith("08"):
            return "connection_failed"
        return "database_error"


class ProcedureRunner:
    """Wywołuje tylko procedury z katalogu i tylko z zadeklarowanymi parametrami.

    Filtry z katalogu (`filter: true`) zawężają wiersze w pamięci, a płachty (`sheet: true`)
    są trzymane w pamięci podręcznej, żeby kolejne zawężenia nie czytały całości z bazy.
    """

    def __init__(
        self,
        catalog: Catalog,
        database: Database,
        max_rows: int = 20_000,
        sheet_cache_seconds: float = 300,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._catalog = catalog
        self._database = database
        self._max_rows = max_rows
        self._sheet_cache_seconds = sheet_cache_seconds
        self._clock = clock
        self._aggregator = Aggregator()
        # Klucz: (procedura, parametry procedury) → (czas pobrania, wynik).
        self._sheets: dict[tuple[str, str], tuple[float, QueryResult]] = {}
        # Licznik akcji: odczyt, który zaczął się przed akcją, nie zapisze starych danych.
        self._generation = 0

    def read(
        self, source_name: str, raw_params: dict[str, object], aggregate: Aggregate | None = None
    ) -> QueryResult:
        """Dane źródła z katalogu (endpoint /data/{source}) po filtrach i agregacji.

        Płachty są przycinane do limitu wierszy; `total_rows` mówi, ile pasowało.
        """
        source = self._catalog.datasource(source_name)
        if aggregate is not None:
            errors = self._aggregator.errors(source, aggregate)
            if errors:
                raise CatalogError("; ".join(errors))
        procedure_params, filters = source.split_params(source.convert_params(raw_params))
        result = self._fetch(source, procedure_params)
        rows = [row for row in result.rows if self._matches(row, filters)]
        columns, column_info = result.columns, None
        if aggregate is not None:
            rows = self._aggregator.apply(source, aggregate, rows)
            column_info = self._aggregator.result_source(source, aggregate).columns
            columns = [column.name for column in column_info]
        shown = rows[: self._max_rows] if source.sheet else rows
        return QueryResult(
            columns=columns, rows=shown, total_rows=len(rows), column_info=column_info
        )

    def execute(self, action_name: str, raw_params: dict[str, object]) -> QueryResult:
        """Akcja modyfikująca z katalogu (endpoint /actions/{action})."""
        action = self._catalog.action(action_name)
        try:
            return self._database.execute_procedure(action.name, action.convert_params(raw_params))
        finally:
            # Akcja mogła zmienić dane – płachty pobierzemy od nowa przy następnym odczycie.
            self._generation += 1
            self._sheets.clear()

    def _fetch(self, source: DataSource, params: dict[str, object]) -> QueryResult:
        if not source.sheet:
            return self._database.execute_procedure(source.name, params)
        key = (source.name, repr(sorted(params.items())))
        cached = self._sheets.get(key)
        now = self._clock()
        if cached is not None and now - cached[0] < self._sheet_cache_seconds:
            return cached[1]
        generation = self._generation
        result = self._database.execute_procedure(source.name, params)
        if generation == self._generation:
            self._sheets[key] = (now, result)
        return result

    def _matches(self, row: dict[str, object], filters: dict[str, object]) -> bool:
        return all(self._same(row.get(name), expected) for name, expected in filters.items())

    def _same(self, actual: object, expected: object) -> bool:
        # Kolumna datetime porównywana z filtrem daty: liczy się sam dzień.
        if isinstance(actual, dt.datetime) and not isinstance(expected, dt.datetime):
            actual = actual.date()
        # Tekst bez względu na wielkość liter i spacje na brzegach: agent może wpisać
        # „france” zamiast „France”.
        if isinstance(actual, str) and isinstance(expected, str):
            return actual.strip().casefold() == expected.strip().casefold()
        return actual == expected
