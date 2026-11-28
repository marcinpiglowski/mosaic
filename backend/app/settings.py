"""Konfiguracja aplikacji wczytywana z pliku .env w katalogu głównym repozytorium."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Ustawienia backendu: połączenie z bazą, model agenta i klucz API."""

    model_config = SettingsConfigDict(
        env_prefix="MOSAIC_",
        env_file=REPOSITORY_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    db_connection_string: str
    agent_model: str = "claude-sonnet-5-5"
    # Standardowa nazwa zmiennej (bez prefiksu MOSAIC_), tak jak w dokumentacji Anthropic.
    anthropic_api_key: SecretStr = Field(
        default=SecretStr(""), validation_alias="ANTHROPIC_API_KEY"
    )
    catalog_dir: Path = REPOSITORY_ROOT / "backend" / "catalog"
    # Najwięcej wierszy płachty w jednej odpowiedzi /data – płachta bez filtrów nie zadławi
    # przeglądarki. Źródła dedykowane zwracają zawsze całość.
    max_rows: int = 20_000
    # Jak długo płachta leży w pamięci backendu (akcje i tak czyszczą ją od razu).
    sheet_cache_seconds: float = 300
