import pytest
from pydantic import ValidationError

from app.catalog import Catalog, ColumnRole, DataSource, ValueType
from app.errors import CatalogError, UnknownCatalogItemError
from app.settings import Settings

CATALOG = Catalog.from_directory(Settings().catalog_dir)


def test_every_reference_points_to_a_declared_entity_field() -> None:
    entities = {entity.name: entity for entity in CATALOG.entities}
    references = [
        *(column.refers_to for source in CATALOG.datasources for column in source.columns),
        *(
            param.refers_to
            for spec in [*CATALOG.datasources, *CATALOG.actions]
            for param in spec.params
        ),
    ]

    for reference in filter(None, references):
        entity_name, field = reference.split(".")
        assert entity_name in entities, reference
        assert entities[entity_name].key == field, reference


def test_every_measure_declares_whether_it_can_be_summed() -> None:
    measures = [c for s in CATALOG.datasources for c in s.columns if c.role is ColumnRole.MEASURE]

    assert measures
    assert all(column.summable is not None for column in measures)


def test_search_finds_orders_by_business_word() -> None:
    names = [spec.name for spec in CATALOG.search("zamówienia klienta")]

    assert "app.GetOrdersByCustomer" in names


def test_search_puts_sheets_after_dedicated_sources() -> None:
    results = CATALOG.search("zamówienia")
    sheets = [isinstance(spec, DataSource) and spec.sheet for spec in results]

    assert True in sheets
    assert sheets == sorted(sheets)


def test_filter_without_a_matching_column_is_rejected() -> None:
    with pytest.raises(ValidationError, match="needs a column of the same name"):
        DataSource.model_validate(
            {
                "name": "app.X",
                "description": "x",
                "params": [
                    {
                        "name": "Year",
                        "type": "int",
                        "required": False,
                        "filter": True,
                        "description": "x",
                    }
                ],
                "columns": [{"name": "OrderYear", "type": "int", "label": "Rok", "role": "key"}],
            }
        )


def test_required_filter_is_rejected() -> None:
    with pytest.raises(ValidationError, match="must be optional"):
        DataSource.model_validate(
            {
                "name": "app.X",
                "description": "x",
                "params": [{"name": "Year", "type": "int", "filter": True, "description": "x"}],
                "columns": [{"name": "Year", "type": "int", "label": "Rok", "role": "key"}],
            }
        )


def test_every_sheet_has_filters() -> None:
    sheets = [source for source in CATALOG.datasources if source.sheet]

    assert sheets
    assert all(any(param.filter for param in sheet.params) for sheet in sheets)


def test_search_without_matches_returns_whole_catalog() -> None:
    assert len(CATALOG.search("xyzzy")) == len(CATALOG.datasources) + len(CATALOG.actions)


def test_unknown_datasource_raises_with_available_names() -> None:
    with pytest.raises(UnknownCatalogItemError, match=r"app\.GetCustomers"):
        CATALOG.datasource("app.Nope")


@pytest.mark.parametrize(
    ("value_type", "raw", "expected"),
    [
        (ValueType.INT, "42", 42),
        (ValueType.INT, 42.0, 42),
        (ValueType.BOOL, "true", True),
        (ValueType.STRING, " x ", "x"),
    ],
)
def test_value_type_converts_request_values(
    value_type: ValueType, raw: object, expected: object
) -> None:
    assert value_type.convert(raw) == expected


@pytest.mark.parametrize(("value_type", "raw"), [(ValueType.INT, "4.5"), (ValueType.INT, True)])
def test_value_type_rejects_invalid_values(value_type: ValueType, raw: object) -> None:
    with pytest.raises(CatalogError):
        value_type.convert(raw)
