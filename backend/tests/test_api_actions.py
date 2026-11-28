"""Akcja DeleteOrder na prawdziwej bazie – usuwa jedno zamówienie.

Reset bazy: sql/01_restore_database.sql.
"""

from typing import cast

from fastapi.testclient import TestClient

type Row = dict[str, object]


def orders_of_busiest_customer(client: TestClient) -> tuple[int, list[Row]]:
    """Klient z największą liczbą zamówień i jego zamówienia (wybierany dynamicznie)."""
    customers = cast(list[Row], client.get("/data/app.GetCustomers").json()["rows"])
    busiest = max(customers, key=lambda row: cast(int, row["OrderCount"]))
    customer_id = cast(int, busiest["CustomerID"])
    orders = client.get("/data/app.GetOrdersByCustomer", params={"CustomerID": customer_id})
    return customer_id, cast(list[Row], orders.json()["rows"])


def test_delete_order_removes_order_and_its_lines(client: TestClient) -> None:
    customer_id, orders = orders_of_busiest_customer(client)
    order_id = cast(int, orders[0]["SalesOrderID"])

    response = client.post("/actions/app.DeleteOrder", json={"params": {"SalesOrderID": order_id}})

    assert response.status_code == 200
    assert response.json()["rows"] == [{"DeletedCount": 1}]
    remaining = client.get("/data/app.GetOrdersByCustomer", params={"CustomerID": customer_id})
    assert order_id not in [row["SalesOrderID"] for row in remaining.json()["rows"]]
    lines = client.get("/data/app.GetOrderLines", params={"SalesOrderID": order_id})
    assert lines.json()["rows"] == []


def test_deleting_missing_order_reports_zero(client: TestClient) -> None:
    response = client.post("/actions/app.DeleteOrder", json={"params": {"SalesOrderID": -1}})

    assert response.json()["rows"] == [{"DeletedCount": 0}]


def test_unknown_action_is_not_found(client: TestClient) -> None:
    response = client.post("/actions/app.DropDatabase", json={"params": {}})

    assert response.status_code == 404


def test_action_without_required_parameter_is_rejected(client: TestClient) -> None:
    response = client.post("/actions/app.DeleteOrder", json={"params": {}})

    assert response.status_code == 400
