from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import VISIBLE_ANIMAL_SQL


class AddAnimalToFavoritesCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, animal_id: int) -> None:
        """Dodaje zwierzę do ulubionych użytkownika.

        Tylko widoczna karta (BR-008, BR-012, R6, D13).
        INSERT OR IGNORE — idempotentne.
        """
        # Sprawdź czy karta jest widoczna publicznie
        visible = self.connection.execute(
            text(f"""
                SELECT 1 FROM animals a
                JOIN shelters s ON s.id = a.shelter_id
                WHERE a.id = :id AND {VISIBLE_ANIMAL_SQL}
            """),
            {"id": animal_id},
        ).first()

        if visible is None:
            raise NotFoundError()

        # INSERT OR IGNORE - jeśli już istnieje, nic nie robi
        self.connection.execute(
            text("""
                INSERT OR IGNORE INTO favorite_animals (user_id, animal_id)
                VALUES (:user_id, :animal_id)
            """),
            {"user_id": user_id, "animal_id": animal_id},
        )