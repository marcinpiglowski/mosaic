"""Zapisane widoki na prawdziwej bazie (tabela app.SavedView); testy sprzątają po sobie."""

import json
import uuid

from fastapi.testclient import TestClient

from app.settings import REPOSITORY_ROOT

EXAMPLE = json.loads(
    (REPOSITORY_ROOT / "frontend" / "src" / "examples" / "sales-dashboard.json").read_text(
        encoding="utf-8"
    )
)


def test_saved_view_is_listed_and_can_be_opened(client: TestClient) -> None:
    name = f"Test {uuid.uuid4().hex[:8]}"

    saved = client.post("/views", json={"name": name, "definition": EXAMPLE}).json()
    try:
        assert {"id": saved["id"], "name": name} in client.get("/views").json()
        opened = client.get(f"/views/{saved['id']}").json()
        assert opened["name"] == name
        assert opened["definition"]["title"] == EXAMPLE["title"]
        assert [c["id"] for c in opened["definition"]["components"]] == [
            c["id"] for c in EXAMPLE["components"]
        ]
    finally:
        client.delete(f"/views/{saved['id']}")


def test_saving_under_existing_name_overwrites_the_view(client: TestClient) -> None:
    name = f"Test {uuid.uuid4().hex[:8]}"
    first = client.post("/views", json={"name": name, "definition": EXAMPLE}).json()
    try:
        changed = {**EXAMPLE, "title": "Zmieniony tytuł"}
        second = client.post("/views", json={"name": name, "definition": changed}).json()

        assert second["id"] == first["id"]
        assert (
            client.get(f"/views/{first['id']}").json()["definition"]["title"] == "Zmieniony tytuł"
        )
    finally:
        client.delete(f"/views/{first['id']}")


def test_invalid_view_is_not_saved(client: TestClient) -> None:
    broken = {**EXAMPLE, "components": [{**EXAMPLE["components"][0], "value_field": "Rok"}]}

    response = client.post("/views", json={"name": "Zły widok", "definition": broken})

    assert response.status_code == 400
    assert "unknown column 'Rok'" in response.json()["error"]


def test_missing_view_is_not_found(client: TestClient) -> None:
    assert client.get("/views/-1").status_code == 404
    assert client.delete("/views/-1").status_code == 404


def test_blank_name_is_rejected(client: TestClient) -> None:
    response = client.post("/views", json={"name": "   ", "definition": EXAMPLE})

    assert response.status_code == 422


def test_name_differing_only_in_case_overwrites_and_keeps_stored_name(client: TestClient) -> None:
    name = f"Test {uuid.uuid4().hex[:8]}"
    first = client.post("/views", json={"name": name, "definition": EXAMPLE}).json()
    try:
        second = client.post("/views", json={"name": name.upper(), "definition": EXAMPLE}).json()

        assert second == {"id": first["id"], "name": name}
    finally:
        client.delete(f"/views/{first['id']}")
