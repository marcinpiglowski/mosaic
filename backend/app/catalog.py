"""Katalog klocków: encje, źródła danych, akcje i typy komponentów wczytane z YAML."""

import datetime as dt
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.errors import CatalogError, UnknownCatalogItemError


class CatalogModel(BaseModel):
    """Wspólna konfiguracja modeli katalogu: niemutowalne, bez nieznanych pól."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ValueType(StrEnum):
    INT = "int"
    DECIMAL = "decimal"
    STRING = "string"
    DATE = "date"
    BOOL = "bool"

    def convert(self, value: object) -> object:
        """Zamienia wartość z żądania (tekst z URL albo JSON) na typ parametru procedury."""
        if value is None:
            return None
        try:
            return self._convert(value)
        except (ValueError, TypeError, InvalidOperation) as exc:
            raise CatalogError(f"value {value!r} is not a valid {self.value}") from exc

    def _convert(self, value: object) -> object:
        text = str(value).strip()
        match self:
            case ValueType.INT:
                if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
                    raise ValueError(value)
                return int(float(text)) if isinstance(value, float) else int(text)
            case ValueType.DECIMAL:
                return Decimal(text)
            case ValueType.DATE:
                return dt.date.fromisoformat(text[:10])
            case ValueType.BOOL:
                if text.lower() not in {"true", "false", "1", "0"}:
                    raise ValueError(value)
                return text.lower() in {"true", "1"}
            case ValueType.STRING:
                return text


class ColumnRole(StrEnum):
    KEY = "key"
    DIMENSION = "dimension"
    MEASURE = "measure"
    ATTRIBUTE = "attribute"


class Entity(CatalogModel):
    name: str
    description: str
    key: str
    belongs_to: str | None = None


class Parameter(CatalogModel):
    name: str
    type: ValueType
    required: bool = True
    description: str
    refers_to: str | None = Field(default=None, description="Entity.Field this value identifies")
    # Filtr nie trafia do procedury: backend zawęża wiersze po kolumnie o tej samej nazwie.
    filter: bool = Field(
        default=False,
        description="Narrows the rows by equality on the column of the same name (in memory)",
    )


class Column(CatalogModel):
    name: str
    type: ValueType
    label: str
    role: ColumnRole
    description: str | None = None
    unit: str | None = None
    summable: bool | None = None
    granularity: str | None = None
    refers_to: str | None = None


class ProcedureSpec(CatalogModel):
    """Wspólna część źródła danych i akcji: nazwa procedury, opis i parametry."""

    name: str
    description: str
    entity: str | None = None
    params: list[Parameter] = []

    def convert_params(self, raw: dict[str, object]) -> dict[str, object]:
        """Sprawdza parametry z żądania z deklaracją i zamienia je na właściwe typy."""
        declared = {param.name: param for param in self.params}
        unknown = sorted(set(raw) - set(declared))
        if unknown:
            raise CatalogError(
                f"unknown parameter(s) {unknown} for {self.name}; declared: {sorted(declared)}"
            )
        converted: dict[str, object] = {}
        for name, param in declared.items():
            value = param.type.convert(raw.get(name))
            if value is None and param.required:
                raise CatalogError(f"missing required parameter {name} for {self.name}")
            if value is not None:
                converted[name] = value
        return converted


class DataSource(ProcedureSpec):
    columns: list[Column]
    # Płachta: ogólne źródło z całą encją, zawężane filtrami; dedykowane źródła mają pierwszeństwo.
    sheet: bool = Field(
        default=False,
        description="General wide source narrowed by filters; prefer a dedicated source",
    )
    # Etykieta kolumny `RowCount` w wyniku agregacji (count), np. „Liczba zamówień”.
    count_label: str = "Liczba wierszy"

    @model_validator(mode="after")
    def _check_filters(self) -> Self:
        for param in self.params:
            if not param.filter:
                continue
            column = self.column(param.name)
            if column is None or column.type is not param.type:
                raise ValueError(
                    f"{self.name}: filter {param.name} needs a column of the same name and type"
                )
            if param.required:
                raise ValueError(f"{self.name}: filter {param.name} must be optional")
            if param.type is ValueType.DECIMAL:
                raise ValueError(f"{self.name}: filter {param.name} cannot be a decimal")
        return self

    def column(self, name: str) -> Column | None:
        return next((column for column in self.columns if column.name == name), None)

    @property
    def column_names(self) -> list[str]:
        return [column.name for column in self.columns]

    def split_params(
        self, converted: dict[str, object]
    ) -> tuple[dict[str, object], dict[str, object]]:
        """Dzieli przekonwertowane parametry na parametry procedury i filtry wierszy."""
        filters = {param.name for param in self.params if param.filter}
        procedure = {name: value for name, value in converted.items() if name not in filters}
        return procedure, {name: value for name, value in converted.items() if name in filters}


class Action(ProcedureSpec):
    operation: str
    confirm: bool = True
    confirm_message: str

    @model_validator(mode="after")
    def _check_no_filters(self) -> Self:
        if any(param.filter for param in self.params):
            raise ValueError(f"{self.name}: actions cannot have filters")
        return self


class ComponentType(CatalogModel):
    type: str
    description: str
    selection: str


class Catalog(CatalogModel):
    """Cały katalog; wyszukiwanie po nazwie i słowach kluczowych."""

    entities: list[Entity]
    datasources: list[DataSource]
    actions: list[Action]
    components: list[ComponentType]

    @classmethod
    def from_directory(cls, directory: Path) -> Catalog:
        """Wczytuje datasources.yaml, actions.yaml i components.yaml z katalogu."""
        sources = cls._read_yaml(directory / "datasources.yaml")
        return cls.model_validate(
            {
                "entities": sources["entities"],
                "datasources": sources["datasources"],
                "actions": cls._read_yaml(directory / "actions.yaml")["actions"],
                "components": cls._read_yaml(directory / "components.yaml")["components"],
            }
        )

    def datasource(self, name: str) -> DataSource:
        found = next((source for source in self.datasources if source.name == name), None)
        if found is None:
            raise UnknownCatalogItemError(
                f"unknown data source {name!r}; available: {[s.name for s in self.datasources]}"
            )
        return found

    def action(self, name: str) -> Action:
        found = next((action for action in self.actions if action.name == name), None)
        if found is None:
            raise UnknownCatalogItemError(
                f"unknown action {name!r}; available: {[a.name for a in self.actions]}"
            )
        return found

    def procedure(self, name: str) -> DataSource | Action:
        """Źródło danych albo akcja o podanej nazwie."""
        specs: list[DataSource | Action] = [*self.datasources, *self.actions]
        found = next((spec for spec in specs if spec.name == name), None)
        if found is None:
            raise UnknownCatalogItemError(f"unknown data source or action {name!r}")
        return found

    def has_datasource(self, name: str) -> bool:
        return any(source.name == name for source in self.datasources)

    def search(self, query: str) -> list[ProcedureSpec]:
        """Źródła i akcje, w których opisie, nazwie lub kolumnach występuje któreś słowo.

        Pusty wynik dla niepustego zapytania zwraca całość – katalog jest mały, a agent
        i tak wybiera na podstawie opisów. Płachty są na końcu: dedykowane źródła mają
        pierwszeństwo.
        """
        words = [word.lower() for word in query.split() if len(word) > 2]
        specs: list[ProcedureSpec] = [*self.datasources, *self.actions]
        matching = [spec for spec in specs if any(w in self._search_text(spec) for w in words)]
        return sorted(
            matching or specs, key=lambda spec: isinstance(spec, DataSource) and spec.sheet
        )

    def _search_text(self, spec: ProcedureSpec) -> str:
        parts = [spec.name, spec.description, spec.entity or ""]
        parts += [f"{param.name} {param.description}" for param in spec.params]
        if isinstance(spec, DataSource):
            parts += [f"{c.name} {c.label} {c.description or ''}" for c in spec.columns]
        return " ".join(parts).lower()

    @staticmethod
    def _read_yaml(path: Path) -> dict[str, list[object]]:
        with path.open(encoding="utf-8") as file:
            content: dict[str, list[object]] = yaml.safe_load(file)
        return content
