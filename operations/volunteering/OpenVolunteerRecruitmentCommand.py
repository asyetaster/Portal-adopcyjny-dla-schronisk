from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError
from operations.volunteering import ensure_shelter_writable


class OpenVolunteerRecruitmentCommand:
    """Otwiera nabór wolontariuszy. Wymaga zatwierdzonej placówki i zapisanej oferty (RB-001)."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int) -> None:
        status = ensure_shelter_writable(self.connection, shelter_id)
        if status != "Approved":
            raise BusinessRuleError("Nabór można otworzyć dopiero po zatwierdzeniu placówki.")

        offer = self.connection.execute(
            text("SELECT recruitment_open FROM volunteering_offers WHERE shelter_id = :id"),
            {"id": shelter_id},
        ).mappings().first()
        if offer is None:
            raise BusinessRuleError("Najpierw zapisz ofertę wolontariatu.")
        if offer["recruitment_open"]:
            raise BusinessRuleError("Nabór jest już otwarty.")

        self.connection.execute(
            text("""
                UPDATE volunteering_offers
                SET
                    recruitment_open = 1,
                    recruitment_changed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    updated_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
            """),
            {"shelter_id": shelter_id, "actor_id": actor_id},
        )
