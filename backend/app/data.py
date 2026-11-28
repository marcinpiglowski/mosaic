"""Dostęp do SQL Servera. Jedyny moduł, który importuje pyodbc."""

from collections.abc import Iterator
from contextlib import contextmanager

import pyodbc

from app.errors import DatabaseError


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
