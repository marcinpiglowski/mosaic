"""ProcedureRunner bez bazy: filtry w pamięci, limit wierszy i pamięć podręczna płacht."""

import datetime as dt
from collections.abc import Callable

from app.catalog import Catalog
from app.data import Database, ProcedureRunner, QueryResult
from app.settings import Settings

CATALOG = Catalog.from_directory(Settings().catalog_dir)

ORDERS: list[dict[str, object]] = [
    {
        "SalesOrderID": 1,
        "OrderYear": 2024,
        "OrderDate": dt.datetime(2024, 5, 1),
        "Status": "Wysłane",
    },
    {
        "SalesOrderID": 2,
        "OrderYear": 2024,
        "OrderDate": dt.datetime(2024, 6, 1),
        "Status": "Anulowane ",
    },
    {
        "SalesOrderID": 3,
        "OrderYear": 2025,
        "OrderDate": dt.datetime(2025, 1, 1),
        "Status": "Wysłane",
    },
]


class FakeDatabase(Database):
    """Atrapa bazy: zwraca stałe wiersze i liczy wywołania procedur."""

    def __init__(self) -> None:
        super().__init__("")
        self.calls: list[str] = []
        # Wywoływane w trakcie odczytu płachty – udaje równoległe żądanie innego użytkownika.
        self.while_reading_sheet: Callable[[], object] | None = None

    def execute_procedure(self, name: str, params: dict[str, object]) -> QueryResult:
        self.calls.append(name)
        if name == "app.GetOrdersSheet" and self.while_reading_sheet:
            self.while_reading_sheet()
        rows: list[dict[str, object]] = (
            ORDERS if name == "app.GetOrdersSheet" else [{"DeletedCount": 1}]
        )
        return QueryResult(columns=list(rows[0]), rows=rows, total_rows=len(rows))


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def make_runner(max_rows: int = 100) -> tuple[ProcedureRunner, FakeDatabase, Clock]:
    database, clock = FakeDatabase(), Clock()
    runner = ProcedureRunner(
        CATALOG, database, max_rows=max_rows, sheet_cache_seconds=60, clock=clock
    )
    return runner, database, clock


def test_filters_keep_rows_equal_to_every_filter() -> None:
    runner, _, _ = make_runner()

    result = runner.read("app.GetOrdersSheet", {"OrderYear": "2024", "Status": "wysłane"})

    assert [row["SalesOrderID"] for row in result.rows] == [1]
    assert result.total_rows == 1


def test_rows_are_cut_to_the_limit_but_the_total_is_kept() -> None:
    runner, _, _ = make_runner(max_rows=2)

    result = runner.read("app.GetOrdersSheet", {})

    assert len(result.rows) == 2
    assert result.total_rows == 3


def test_sheet_is_read_from_the_database_once_and_reused_for_other_filters() -> None:
    runner, database, _ = make_runner()

    runner.read("app.GetOrdersSheet", {"OrderYear": "2024"})
    runner.read("app.GetOrdersSheet", {"OrderYear": "2025"})

    assert database.calls == ["app.GetOrdersSheet"]


def test_action_clears_the_sheet_cache() -> None:
    runner, database, _ = make_runner()
    runner.read("app.GetOrdersSheet", {})

    runner.execute("app.DeleteOrder", {"SalesOrderID": 1})
    runner.read("app.GetOrdersSheet", {})

    assert database.calls == ["app.GetOrdersSheet", "app.DeleteOrder", "app.GetOrdersSheet"]


def test_dedicated_sources_are_not_cut_to_the_limit() -> None:
    runner, _, _ = make_runner(max_rows=0)

    result = runner.read("app.GetOrdersByCustomer", {"CustomerID": "1"})

    assert len(result.rows) == result.total_rows == 1


def test_read_running_during_an_action_does_not_cache_stale_rows() -> None:
    runner, database, _ = make_runner()
    database.while_reading_sheet = lambda: runner.execute("app.DeleteOrder", {"SalesOrderID": 1})
    runner.read("app.GetOrdersSheet", {})

    database.while_reading_sheet = None
    runner.read("app.GetOrdersSheet", {})

    assert database.calls.count("app.GetOrdersSheet") == 2


def test_text_filter_ignores_surrounding_spaces() -> None:
    runner, _, _ = make_runner()

    # W danych testowych status zamówienia 2 ma spację na końcu („Anulowane ”).
    result = runner.read("app.GetOrdersSheet", {"Status": "anulowane"})

    assert [row["SalesOrderID"] for row in result.rows] == [2]


def test_sheet_cache_expires() -> None:
    runner, database, clock = make_runner()
    runner.read("app.GetOrdersSheet", {})

    clock.now = 61
    runner.read("app.GetOrdersSheet", {})

    assert database.calls == ["app.GetOrdersSheet", "app.GetOrdersSheet"]
