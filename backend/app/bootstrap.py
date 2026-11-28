"""Composition root: składa wszystkie obiekty aplikacji w jednym miejscu (API i adk web)."""

from dataclasses import dataclass

from google.adk.agents import LlmAgent

from app.agent import ViewDesignerAgentFactory, ViewDesignTools
from app.catalog import Catalog
from app.data import Database, ProcedureRunner
from app.settings import Settings
from app.validator import ViewValidator
from app.views import SavedViewRepository


@dataclass(frozen=True, slots=True)
class Services:
    """Gotowe, połączone ze sobą obiekty aplikacji."""

    settings: Settings
    catalog: Catalog
    database: Database
    runner: ProcedureRunner
    validator: ViewValidator
    saved_views: SavedViewRepository
    tools: ViewDesignTools

    @classmethod
    def from_settings(cls, settings: Settings) -> Services:
        catalog = Catalog.from_directory(settings.catalog_dir)
        database = Database(settings.db_connection_string)
        validator = ViewValidator(catalog)
        saved_views = SavedViewRepository(database)
        return cls(
            settings=settings,
            catalog=catalog,
            database=database,
            runner=ProcedureRunner(
                catalog,
                database,
                max_rows=settings.max_rows,
                sheet_cache_seconds=settings.sheet_cache_seconds,
            ),
            validator=validator,
            saved_views=saved_views,
            # Narzędzia agenta dostają katalog, walidator i zapis widoków – nigdy odczytu danych.
            tools=ViewDesignTools(catalog, validator, saved_views),
        )

    def create_agent(self) -> LlmAgent:
        return ViewDesignerAgentFactory(self.settings, self.tools).create()
