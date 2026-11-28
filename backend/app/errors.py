"""Wyjątki aplikacji. Komunikaty po angielsku, bo część z nich trafia do agenta."""


class MosaicError(Exception):
    """Bazowy wyjątek Mosaic."""


class CatalogError(MosaicError):
    """Nieznane źródło lub akcja, zły parametr – wejście niezgodne z katalogiem."""


class UnknownCatalogItemError(CatalogError):
    """Źródło danych lub akcja, której nie ma w katalogu."""


class DatabaseError(MosaicError):
    """Błąd bazy sprowadzony do kategorii, bez treści komunikatu SQL (może zawierać dane)."""

    def __init__(self, category: str) -> None:
        super().__init__(f"database error: {category}")
        self.category = category


class InvalidViewError(MosaicError):
    """Definicja widoku niezgodna z katalogiem (lista błędów walidatora)."""

    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


class ViewNotFoundError(MosaicError):
    """Zapisany widok o podanym identyfikatorze nie istnieje."""
