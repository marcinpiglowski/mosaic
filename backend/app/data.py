"""Dostęp do SQL Servera. Jedyny moduł, który importuje pyodbc."""

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal

import pyodbc
from pydantic import BaseModel, ConfigDict

from app.catalog import Catalog
from app.errors import DatabaseError


class QueryResult(BaseModel):
    """Wynik procedury: nazwy kolumn i wiersze (kolumna → wartość)."""

    model_config = ConfigDict(frozen=True)

    columns: list[str]
    rows: list[dict[str, object]]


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
                return QueryResult(columns=[], rows=[])
            columns = [column[0] for column in cursor.description]
            rows = [
                {
                    column: self._display_value(value)
                    for column, value in zip(columns, row, strict=True)
                }
                for row in cursor.fetchall()
            ]
        return QueryResult(columns=columns, rows=rows)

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
    """Wywołuje tylko procedury z katalogu i tylko z zadeklarowanymi parametrami."""

    def __init__(self, catalog: Catalog, database: Database) -> None:
        self._catalog = catalog
        self._database = database

    def read(self, source_name: str, raw_params: dict[str, object]) -> QueryResult:
        """Dane źródła z katalogu (endpoint /data/{source})."""
        source = self._catalog.datasource(source_name)
        return self._database.execute_procedure(source.name, source.convert_params(raw_params))

    def execute(self, action_name: str, raw_params: dict[str, object]) -> QueryResult:
        """Akcja modyfikująca z katalogu (endpoint /actions/{action})."""
        action = self._catalog.action(action_name)
        return self._database.execute_procedure(action.name, action.convert_params(raw_params))
