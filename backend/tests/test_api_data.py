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
    params = {param.name: SAMPLE_PARAMS[param.name] for param in source.params}

    response = client.get(f"/data/{source.name}", params=params)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["columns"] == source.column_names
    assert len(body["rows"]) > 0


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
