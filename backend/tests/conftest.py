"""Wspólne fixtures testów backendu."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api import create_app


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    """Klient HTTP aplikacji z konfiguracją z .env (prawdziwa baza AdventureWorksPOC)."""
    with TestClient(create_app()) as test_client:
        yield test_client
