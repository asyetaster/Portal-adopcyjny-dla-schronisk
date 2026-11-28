from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.shelter import get_shelter_status


class RevokeShelterInvitationCommand:
    """Kierownik anuluje otwarte zaproszenie - link z maila przestaje działać."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, invitation_id: int) -> None:
        if get_shelter_status(self.connection, shelter_id) == "Blocked":
            raise BusinessRuleError("Placówka jest zablokowana — panel działa tylko do odczytu.")

        result = self.connection.execute(
            text("""
                UPDATE shelter_invitations
                SET revoked_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
                  AND shelter_id = :shelter_id
                  AND accepted_at IS NULL
                  AND revoked_at IS NULL
            """),
            {"id": invitation_id, "shelter_id": shelter_id},
        )
        if result.rowcount == 0:
            raise NotFoundError()
