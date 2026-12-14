from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError
from operations.volunteering import clean, ensure_shelter_writable


class CloseVolunteerRecruitmentCommand:
    """Zamyka nabór. Istniejące zgłoszenia zostają bez zmian (R11, BR-062).

    ``reason`` jest tylko sprawdzany (schemat nie ma na niego kolumny).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, reason: str = "") -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        clean(reason, "Powód", max_length=1000)

        row = self.connection.execute(
            text("SELECT recruitment_open FROM volunteering_offers WHERE shelter_id = :id"),
            {"id": shelter_id},
        ).mappings().first()
        if row is None or not row["recruitment_open"]:
            raise BusinessRuleError("Nabór jest już zamknięty.")

        self.connection.execute(
            text("""
                UPDATE volunteering_offers
                SET
                    recruitment_open = 0,
                    recruitment_changed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    updated_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
            """),
            {"shelter_id": shelter_id, "actor_id": actor_id},
        )
