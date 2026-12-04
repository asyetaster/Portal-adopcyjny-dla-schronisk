from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import NotFoundError


class RemoveAnimalFromFavoritesCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, animal_id: int) -> None:
        """Usuwa zwierzę z ulubionych użytkownika.

        Idempotentne — jeśli nie ma w ulubionych, nic nie robi.
        """
        self.connection.execute(
            text("""
                DELETE FROM favorite_animals
                WHERE user_id = :user_id AND animal_id = :animal_id
            """),
            {"user_id": user_id, "animal_id": animal_id},
        )