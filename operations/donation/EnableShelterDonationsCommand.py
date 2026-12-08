from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation import load_settings
from operations.errors import BusinessRuleError, NotFoundError
from operations.shelter import get_shelter_status


class EnableShelterDonationsCommand:
    """Admin: włączenie wpłat placówki (BR-055).

    Wymaga zatwierdzonej placówki i zapisanych ustawień. Zatwierdzenie
    placówki samo nie uruchamia płatności (REQUIREMENTS §4.4).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int) -> None:
        status = get_shelter_status(self.connection, shelter_id)
        if status != "Approved":
            raise BusinessRuleError("Wpłaty można włączyć tylko zatwierdzonej placówce.")
        settings = load_settings(self.connection, shelter_id)
        if settings is None:
            raise NotFoundError("Placówka nie skonfigurowała jeszcze wpłat.")
        if settings["enabled"]:
            raise BusinessRuleError("Wpłaty tej placówki są już włączone.")

        self.connection.execute(
            text("""
                UPDATE donation_settings SET
                    enabled = 1,
                    enabled_by = :actor_id,
                    enabled_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    disabled_reason = NULL,
                    disabled_at = NULL
                WHERE shelter_id = :shelter_id
            """),
            {"actor_id": actor_id, "shelter_id": shelter_id},
        )
