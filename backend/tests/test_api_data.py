import json

import pytest
from fastapi.testclient import TestClient

from app.catalog import Catalog, DataSource
from app.settings import Settings

CATALOG = Catalog.from_directory(Settings().catalog_dir)

# Przykładowe wartości parametrów istniejące w AdventureWorks (klient 29825 ma 12 zamówień).
SAMPLE_PARAMS: dict[str, str] = {
    "CustomerID": "29825",
    "SalesOrderID": "43659",
    "Year": "2024",
    "CategoryID": "1",
}


@pytest.mark.parametrize("source", CATALOG.datasources, ids=lambda source: source.name)
def test_every_datasource_returns_rows_with_catalog_columns(
    client: TestClient, source: DataSource
) -> None:
    params = {param.name: SAMPLE_PARAMS[param.name] for param in source.params if not param.filter}

    response = client.get(f"/data/{source.name}", params=params)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["columns"] == source.column_names
    assert len(body["rows"]) > 0


def test_filter_on_a_sheet_keeps_only_matching_rows(client: TestClient) -> None:
    body = client.get("/data/app.GetOrdersSheet", params={"OrderYear": "2022"}).json()

    assert body["rows"]
    assert {row["OrderYear"] for row in body["rows"]} == {2022}
    assert body["total_rows"] == len(body["rows"])


def test_filters_can_be_combined(client: TestClient) -> None:
    params = {"CustomerID": "29825", "OrderYear": "2024"}
    body = client.get("/data/app.GetOrdersSheet", params=params).json()

    assert body["rows"]
    assert {(row["CustomerID"], row["OrderYear"]) for row in body["rows"]} == {(29825, 2024)}


def test_product_filter_finds_the_orders_containing_a_product(client: TestClient) -> None:
    body = client.get("/data/app.GetOrderLinesSheet", params={"ProductID": "870"}).json()

    assert body["rows"]
    assert {row["ProductID"] for row in body["rows"]} == {870}
    assert all(row["SalesOrderNumber"].startswith("SO") for row in body["rows"])


def test_text_filter_ignores_letter_case(client: TestClient) -> None:
    upper = client.get("/data/app.GetCustomers", params={"CountryCode": "FR"}).json()
    lower = client.get("/data/app.GetCustomers", params={"CountryCode": "fr"}).json()

    assert upper["rows"]
    assert {row["CountryCode"] for row in upper["rows"]} == {"FR"}
    assert lower["total_rows"] == upper["total_rows"]


def test_filter_and_procedure_parameter_work_together(client: TestClient) -> None:
    params = {"CategoryID": "1", "Color": "Red"}
    rows = client.get("/data/app.GetProducts", params=params).json()["rows"]

    assert rows
    assert {(row["CategoryName"], row["Color"]) for row in rows} == {("Bikes", "Red")}


def test_unfiltered_sheet_is_cut_to_the_row_limit(client: TestClient) -> None:
    body = client.get("/data/app.GetOrderLinesSheet").json()

    assert len(body["rows"]) == Settings().max_rows
    assert body["total_rows"] > Settings().max_rows


def test_sheet_aggregated_by_country_after_a_filter(client: TestClient) -> None:
    aggregate = {
        "group_by": ["CountryName"],
        "measures": [{"function": "sum", "field": "SubTotal"}, {"function": "count"}],
    }
    params = {"OrderYear": "2022", "_aggregate": json.dumps(aggregate)}

    body = client.get("/data/app.GetOrdersSheet", params=params).json()
    orders = client.get("/data/app.GetOrdersSheet", params={"OrderYear": "2022"}).json()

    assert body["columns"] == ["CountryName", "SubTotal", "RowCount"]
    assert [column["label"] for column in body["column_info"]] == [
        "Kraj",
        "Wartość netto",
        "Liczba zamówień",
    ]
    assert sum(row["RowCount"] for row in body["rows"]) == orders["total_rows"]
    totals = [row["SubTotal"] for row in body["rows"]]
    assert totals == sorted(totals, reverse=True)
    assert body["total_rows"] == len(body["rows"]) == len({r["CountryName"] for r in body["rows"]})


def test_invalid_aggregate_is_rejected(client: TestClient) -> None:
    aggregate = {
        "group_by": ["CountryName"],
        "measures": [{"function": "avg", "field": "SubTotal"}],
    }

    response = client.get("/data/app.GetOrdersSheet", params={"_aggregate": json.dumps(aggregate)})

    assert response.status_code == 400
    assert "invalid aggregate" in response.json()["error"]


def test_aggregate_breaking_catalog_rules_is_rejected(client: TestClient) -> None:
    aggregate = {"group_by": ["CountryName"], "measures": [{"function": "sum", "field": "Status"}]}

    response = client.get("/data/app.GetOrdersSheet", params={"_aggregate": json.dumps(aggregate)})

    assert response.status_code == 400
    assert "not a summable measure" in response.json()["error"]


def test_filter_value_with_wrong_type_is_rejected(client: TestClient) -> None:
    response = client.get("/data/app.GetOrdersSheet", params={"OrderYear": "last"})

    assert response.status_code == 400
    assert "not a valid int" in response.json()["error"]


def test_optional_parameter_can_be_omitted(client: TestClient) -> None:
    all_products = client.get("/data/app.GetProducts").json()["rows"]
    bikes = client.get("/data/app.GetProducts", params={"CategoryID": "1"}).json()["rows"]

    assert len(all_products) > len(bikes) > 0
    assert {row["CategoryName"] for row in bikes} == {"Bikes"}


def test_unknown_datasource_is_not_found(client: TestClient) -> None:
    response = client.get("/data/dbo.sp_who")

    assert response.status_code == 404
    assert "unknown data source" in response.json()["error"]


def test_undeclared_parameter_is_rejected(client: TestClient) -> None:
    response = client.get("/data/app.GetCustomers", params={"TopN": "5"})

    assert response.status_code == 400
    assert "unknown parameter" in response.json()["error"]


def test_missing_required_parameter_is_rejected(client: TestClient) -> None:
    response = client.get("/data/app.GetOrdersByCustomer")

    assert response.status_code == 400
    assert "missing required parameter CustomerID" in response.json()["error"]


def test_parameter_with_wrong_type_is_rejected(client: TestClient) -> None:
    response = client.get("/data/app.GetOrdersByCustomer", params={"CustomerID": "abc"})

    assert response.status_code == 400
    assert "not a valid int" in response.json()["error"]


def test_catalog_endpoint_lists_datasources_and_actions(client: TestClient) -> None:
    body = client.get("/catalog").json()

    assert [source["name"] for source in body["datasources"]] == [
        source.name for source in CATALOG.datasources
    ]
    assert [action["name"] for action in body["actions"]] == ["app.DeleteOrder"]
