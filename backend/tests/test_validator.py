import json
from pathlib import Path

import pytest

from app.catalog import Catalog
from app.models import ViewDefinition, ViewPatch
from app.settings import REPOSITORY_ROOT, Settings
from app.validator import ViewValidator

CATALOG = Catalog.from_directory(Settings().catalog_dir)
VALIDATOR = ViewValidator(CATALOG)
EXAMPLES = sorted((REPOSITORY_ROOT / "frontend" / "src" / "examples").glob("*.json"))


def load_example(name: str) -> dict[str, object]:
    data: dict[str, object] = json.loads(
        (REPOSITORY_ROOT / "frontend" / "src" / "examples" / name).read_text(encoding="utf-8")
    )
    return data


def master_detail_with(**changes: object) -> ViewDefinition:
    """Przykład master-detail z podmienionymi polami drugiego komponentu (zamówienia)."""
    data = load_example("master-detail.json")
    components = data["components"]
    assert isinstance(components, list)
    components[1] = {**components[1], **changes}
    return ViewDefinition.model_validate(data)


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda path: path.name)
def test_every_frontend_example_is_valid(path: Path) -> None:
    view = ViewDefinition.model_validate_json(path.read_text(encoding="utf-8"))

    assert VALIDATOR.validate(view) == []


def test_unknown_source_is_reported_with_available_sources() -> None:
    view = master_detail_with(source={"name": "app.GetInvoices", "params": {}})

    errors = VALIDATOR.validate(view)

    assert any(
        "unknown data source 'app.GetInvoices'" in e and "app.GetCustomers" in e for e in errors
    )


def test_undeclared_parameter_is_reported() -> None:
    view = master_detail_with(
        source={"name": "app.GetOrdersByCustomer", "params": {"CustomerID": 1, "Top": 5}}
    )

    assert VALIDATOR.validate(view) == [
        "component 'orders': unknown parameter 'Top'; declared: ['CustomerID']"
    ]


def test_missing_required_parameter_is_reported() -> None:
    view = master_detail_with(source={"name": "app.GetOrdersByCustomer", "params": {}})

    assert "component 'orders': missing required parameter 'CustomerID'" in VALIDATOR.validate(view)


def test_binding_to_unknown_column_is_reported() -> None:
    view = master_detail_with(
        source={
            "name": "app.GetOrdersByCustomer",
            "params": {"CustomerID": {"from": "customers", "field": "ClientID"}},
        }
    )

    errors = VALIDATOR.validate(view)

    assert len(errors) == 1
    assert "unknown column 'ClientID' in app.GetCustomers" in errors[0]


def test_binding_with_mismatched_type_is_reported() -> None:
    view = master_detail_with(
        source={
            "name": "app.GetOrdersByCustomer",
            "params": {"CustomerID": {"from": "customers", "field": "CustomerName"}},
        }
    )

    assert "has type string, but the parameter needs int" in VALIDATOR.validate(view)[0]


def test_sheet_filters_are_optional_and_validated_like_parameters() -> None:
    unfiltered = master_detail_with(source={"name": "app.GetOrdersSheet", "params": {}})
    wrong_type = master_detail_with(
        source={
            "name": "app.GetOrdersSheet",
            "params": {"OrderYear": {"from": "customers", "field": "CustomerName"}},
        }
    )

    assert VALIDATOR.validate(unfiltered) == []
    assert "parameter 'OrderYear'" in VALIDATOR.validate(wrong_type)[0]


def test_columns_of_aggregated_component_are_the_result_columns() -> None:
    def countries_grid(columns: list[str]) -> ViewDefinition:
        source = {
            "name": "app.GetOrdersSheet",
            "params": {},
            "aggregate": {"group_by": ["CountryName"], "measures": [{"function": "count"}]},
        }
        grid = {"id": "countries", "type": "grid", "source": source, "columns": columns}
        return ViewPatch.model_validate({"upsert_components": [grid]}).apply_to(ViewDefinition())

    assert VALIDATOR.validate(countries_grid(["CountryName", "RowCount"])) == []
    assert "unknown column 'TotalDue'" in VALIDATOR.validate(countries_grid(["TotalDue"]))[0]


def test_chart_over_a_sheet_must_be_aggregated() -> None:
    chart = {
        "id": "chart",
        "type": "chart",
        "chart_type": "bar",
        "source": {"name": "app.GetOrdersSheet", "params": {}},
        "category": "CountryName",
        "series": [{"field": "SubTotal"}],
    }
    view = ViewPatch.model_validate({"upsert_components": [chart]}).apply_to(ViewDefinition())

    assert VALIDATOR.validate(view) == [
        "component 'chart': a chart over the sheet app.GetOrdersSheet must be aggregated"
    ]


def test_aggregated_grid_cannot_have_row_actions() -> None:
    view = master_detail_with(
        source={
            "name": "app.GetOrdersSheet",
            "params": {},
            "aggregate": {
                "group_by": ["CountryName"],
                "measures": [{"function": "max", "field": "SalesOrderID"}],
            },
        },
        actions=[
            {
                "action": "app.DeleteOrder",
                "label": "Usuń",
                "params": {"SalesOrderID": {"row": "MaxSalesOrderID"}},
            }
        ],
    )

    assert "component 'orders': an aggregated grid cannot have row actions" in VALIDATOR.validate(
        view
    )


def test_invalid_aggregate_in_a_view_is_reported() -> None:
    view = master_detail_with(
        source={
            "name": "app.GetOrdersSheet",
            "params": {},
            "aggregate": {"group_by": ["TotalDue"], "measures": [{"function": "count"}]},
        }
    )

    assert (
        "component 'orders': aggregate: cannot group by measure 'TotalDue'; "
        "group by a non-measure column"
    ) in VALIDATOR.validate(view)


def test_binding_to_unknown_component_is_reported() -> None:
    view = master_detail_with(
        source={
            "name": "app.GetOrdersByCustomer",
            "params": {"CustomerID": {"from": "clients", "field": "CustomerID"}},
        }
    )

    assert "refers to unknown component 'clients'" in VALIDATOR.validate(view)[0]


def test_unknown_grid_column_is_reported() -> None:
    view = master_detail_with(columns=["SalesOrderNumber", "Revenue"])

    assert "unknown column 'Revenue' in app.GetOrdersByCustomer" in VALIDATOR.validate(view)[0]


def test_action_with_row_column_from_other_source_is_reported() -> None:
    view = master_detail_with(
        actions=[
            {
                "action": "app.DeleteOrder",
                "label": "Usuń",
                "params": {"SalesOrderID": {"row": "OrderNumber"}},
            }
        ]
    )

    assert "unknown column 'OrderNumber'" in VALIDATOR.validate(view)[0]


def test_pie_chart_with_two_series_is_reported() -> None:
    view = ViewDefinition.model_validate(
        {
            "components": [
                {
                    "id": "categories",
                    "type": "chart",
                    "chart_type": "pie",
                    "source": {"name": "app.GetSalesByCategory", "params": {"Year": 2024}},
                    "category": "CategoryName",
                    "series": [{"field": "Revenue"}, {"field": "CategoryName"}],
                }
            ]
        }
    )

    assert VALIDATOR.validate(view.with_complete_layout()) == [
        "component 'categories': series 'CategoryName' is not a numeric measure",
        "component 'categories': a pie chart needs exactly one series",
    ]


def test_components_depending_on_each_other_are_reported() -> None:
    view = master_detail_with()
    customers = view.components[0].model_copy(
        update={
            "source": view.components[0].source.model_copy(
                update={"params": {}, "name": "app.GetOrdersByCustomer"}
            )
        }
    )
    cyclic = ViewPatch.model_validate(
        {
            "upsert_components": [
                {
                    **customers.model_dump(),
                    "source": {
                        "name": "app.GetOrdersByCustomer",
                        "params": {"CustomerID": {"from": "orders", "field": "SalesOrderID"}},
                    },
                    "columns": None,
                }
            ]
        }
    ).apply_to(view)

    assert any("in a cycle" in error for error in VALIDATOR.validate(cyclic))


def test_patch_adds_component_at_the_end_and_keeps_existing_ones() -> None:
    view = master_detail_with()
    patch = ViewPatch.model_validate(
        {
            "upsert_components": [
                {
                    "id": "products",
                    "type": "grid",
                    "source": {"name": "app.GetProducts", "params": {}},
                }
            ]
        }
    )

    patched = patch.apply_to(view)

    assert patched.components[:3] == view.components
    assert patched.layout.items == ["customers", "orders", "lines", "products"]


def test_patch_removes_component_from_layout() -> None:
    patched = ViewPatch(remove_components=["lines"]).apply_to(master_detail_with())

    assert [component.id for component in patched.components] == ["customers", "orders"]
    assert patched.layout.items == ["customers", "orders"]


def test_component_missing_from_layout_is_reported() -> None:
    data = load_example("master-detail.json")
    data["layout"] = {"direction": "column", "items": ["customers", "orders"]}

    errors = VALIDATOR.validate(ViewDefinition.model_validate(data))

    assert errors == ["component 'lines' is not placed in the layout"]
