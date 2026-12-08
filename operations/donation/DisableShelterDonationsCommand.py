from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation import load_settings, required_text
from operations.errors import BusinessRuleError, NotFoundError


class DisableShelterDonationsCommand:
    """Kierownik albo admin: wyłączenie przyjmowania nowych wpłat.

    Rozpoczęte płatności nie są ruszane: ich status dalej ustala operator.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, reason: str) -> None:
        reason = required_text(reason, "Powód wyłączenia", max_length=1000)
        settings = load_settings(self.connection, shelter_id)
        if settings is None:
            raise NotFoundError("Placówka nie skonfigurowała wpłat.")
        if not settings["enabled"]:
            raise BusinessRuleError("Wpłaty tej placówki są już wyłączone.")

        self.connection.execute(
            text("""
                UPDATE donation_settings SET
                    enabled = 0,
                    disabled_reason = :reason,
                    disabled_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    updated_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
            """),
            {"actor_id": actor_id, "shelter_id": shelter_id, "reason": reason},
        )
