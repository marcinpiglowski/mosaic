"""Repozytorium zapisanych widoków (tabela app.SavedView)."""

from pydantic import BaseModel, ConfigDict

from app.data import Database
from app.errors import ViewNotFoundError
from app.models import ViewDefinition


class SavedViewSummary(BaseModel):
    """Pozycja menu: identyfikator i nazwa widoku."""

    model_config = ConfigDict(frozen=True)

    id: int
    name: str


class SavedView(SavedViewSummary):
    definition: ViewDefinition


class SavedViewRepository:
    """Zapis, lista, odczyt i usuwanie widoków. Zapis pod istniejącą nazwą nadpisuje widok."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def save(self, name: str, definition: ViewDefinition) -> SavedViewSummary:
        """Zapisuje widok pod nazwą; zwraca id i nazwę zapisaną w bazie.

        Baza porównuje nazwy bez rozróżniania wielkości liter, więc „sprzedaż” nadpisuje
        „Sprzedaż” i zostaje przy nazwie z bazy – zwracamy ją, żeby menu i znaczek się zgadzały.
        """
        statement = """
            SET NOCOUNT ON;
            UPDATE app.SavedView SET Definition = ?, UpdatedAt = SYSDATETIME() WHERE Name = ?;
            IF @@ROWCOUNT = 0
                INSERT INTO app.SavedView (Name, Definition) VALUES (?, ?);
            SELECT Id, Name FROM app.SavedView WHERE Name = ?;
        """
        payload = definition.model_dump_json()
        with self._database.connection() as connection:
            row = (
                connection.cursor()
                .execute(statement, payload, name, name, payload, name)
                .fetchone()
            )
        return SavedViewSummary(id=row[0], name=row[1])

    def list(self) -> list[SavedViewSummary]:
        with self._database.connection() as connection:
            rows = (
                connection.cursor()
                .execute("SELECT Id, Name FROM app.SavedView ORDER BY Name")
                .fetchall()
            )
        return [SavedViewSummary(id=row[0], name=row[1]) for row in rows]

    def get(self, view_id: int) -> SavedView:
        with self._database.connection() as connection:
            row = (
                connection.cursor()
                .execute("SELECT Id, Name, Definition FROM app.SavedView WHERE Id = ?", view_id)
                .fetchone()
            )
        if row is None:
            raise ViewNotFoundError(f"saved view {view_id} does not exist")
        definition = ViewDefinition.model_validate_json(row[2])
        return SavedView(id=row[0], name=row[1], definition=definition)

    def delete(self, view_id: int) -> None:
        with self._database.connection() as connection:
            deleted = (
                connection.cursor()
                .execute("DELETE FROM app.SavedView WHERE Id = ?", view_id)
                .rowcount
            )
        if deleted == 0:
            raise ViewNotFoundError(f"saved view {view_id} does not exist")
