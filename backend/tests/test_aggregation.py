"""Agregacja w pamięci bez bazy: sprawdzanie, kolumny wyniku i obliczenia."""

import datetime as dt

import pytest

from app.aggregation import Aggregator
from app.catalog import Catalog, ColumnRole
from app.models import Aggregate
from app.settings import Settings

CATALOG = Catalog.from_directory(Settings().catalog_dir)
ORDERS = CATALOG.datasource("app.GetOrdersSheet")
AGGREGATOR = Aggregator()

ROWS: list[dict[str, object]] = [
    {
        "CountryName": "France",
        "OrderYear": 2024,
        "SubTotal": 10.1,
        "OrderDate": dt.date(2024, 3, 1),
    },
    {
        "CountryName": "France",
        "OrderYear": 2023,
        "SubTotal": 20.2,
        "OrderDate": dt.date(2023, 1, 5),
    },
    {
        "CountryName": "Canada",
        "OrderYear": 2024,
        "SubTotal": 50.0,
        "OrderDate": dt.date(2024, 7, 9),
    },
    {
        "CountryName": "Canada",
        "OrderYear": 2024,
        "SubTotal": None,
        "OrderDate": dt.date(2024, 2, 2),
    },
]


def aggregate(group_by: list[str], *measures: dict[str, str]) -> Aggregate:
    return Aggregate.model_validate({"group_by": group_by, "measures": list(measures)})


def test_sum_count_min_max_per_group_sorted_by_first_measure() -> None:
    spec = aggregate(
        ["CountryName"],
        {"function": "sum", "field": "SubTotal"},
        {"function": "count"},
        {"function": "min", "field": "OrderDate"},
        {"function": "max", "field": "OrderDate"},
    )

    result = AGGREGATOR.apply(ORDERS, spec, ROWS)

    assert result == [
        {
            "CountryName": "Canada",
            "SubTotal": 50.0,
            "RowCount": 2,
            "MinOrderDate": dt.date(2024, 2, 2),
            "MaxOrderDate": dt.date(2024, 7, 9),
        },
        {
            "CountryName": "France",
            "SubTotal": 30.3,
            "RowCount": 2,
            "MinOrderDate": dt.date(2023, 1, 5),
            "MaxOrderDate": dt.date(2024, 3, 1),
        },
    ]


def test_time_groups_are_sorted_ascending() -> None:
    spec = aggregate(["OrderYear"], {"function": "count"})

    result = AGGREGATOR.apply(ORDERS, spec, ROWS)

    assert [row["OrderYear"] for row in result] == [2023, 2024]


def test_result_columns_describe_the_computed_values() -> None:
    spec = aggregate(
        ["SalesOrderID"],
        {"function": "sum", "field": "SubTotal"},
        {"function": "count"},
        {"function": "max", "field": "OrderDate"},
    )

    columns = {c.name: c for c in AGGREGATOR.result_source(ORDERS, spec).columns}

    assert list(columns) == ["SalesOrderID", "SubTotal", "RowCount", "MaxOrderDate"]
    assert columns["SalesOrderID"].role is ColumnRole.KEY  # jedyna kolumna grupy – nadal unikalna
    assert columns["SubTotal"].unit == "USD"
    assert columns["RowCount"].label == "Liczba zamówień"
    assert columns["MaxOrderDate"].label == "Data zamówienia (najpóźniej)"


def test_key_grouped_with_other_columns_stops_being_a_key_but_stays_an_identifier() -> None:
    spec = aggregate(
        ["SalesOrderID", "OrderYear"],
        {"function": "count"},
        {"function": "max", "field": "SalesOrderID"},
    )

    columns = {c.name: c for c in AGGREGATOR.result_source(ORDERS, spec).columns}

    assert columns["SalesOrderID"].role is ColumnRole.ATTRIBUTE
    assert columns["MaxSalesOrderID"].refers_to == "Order.SalesOrderID"


@pytest.mark.parametrize(
    ("group_by", "measure", "error"),
    [
        (["SubTotal"], {"function": "count"}, "cannot group by measure 'SubTotal'"),
        (["Country"], {"function": "count"}, "unknown column 'Country'"),
        (["CountryName"], {"function": "sum", "field": "OrderYear"}, "not a summable measure"),
        (["CountryName"], {"function": "sum"}, "sum needs a field"),
        (["CountryName"], {"function": "count", "field": "SubTotal"}, "takes no field"),
        (["CountryName"], {"function": "min", "field": "Status"}, "not a number or a date"),
    ],
)
def test_invalid_aggregate_is_reported(
    group_by: list[str], measure: dict[str, str], error: str
) -> None:
    errors = AGGREGATOR.errors(ORDERS, aggregate(group_by, measure))

    assert len(errors) == 1
    assert error in errors[0]


def test_duplicate_result_column_is_reported() -> None:
    spec = aggregate(["CountryName"], {"function": "count"}, {"function": "count"})

    assert AGGREGATOR.errors(ORDERS, spec) == ["aggregate: result column 'RowCount' appears twice"]
