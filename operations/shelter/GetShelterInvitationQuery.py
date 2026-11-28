from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.shelter import find_open_invitation


class GetShelterInvitationQuery:
    """Ważne zaproszenie do personelu po tokenie z linku albo None.

    ``account_exists`` mówi, czy ktoś zdążył już założyć konto na ten adres
    (wtedy rejestracja z linku nie ma sensu).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, token: str) -> dict | None:
        invitation = find_open_invitation(self.connection, token)
        if invitation is None:
            return None
        account_exists = self.connection.execute(
            text("SELECT 1 FROM users WHERE email = :email LIMIT 1"),
            {"email": invitation["email"]},
        ).first() is not None
        return {
            "email": invitation["email"],
            "is_manager": bool(invitation["is_manager"]),
            "shelter_name": invitation["shelter_name"],
            "expires_at": invitation["expires_at"],
            "account_exists": account_exists,
        }
