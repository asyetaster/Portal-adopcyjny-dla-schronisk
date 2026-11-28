from sqlalchemy import text
from sqlalchemy.engine import Connection


class ListShelterInvitationsQuery:
    """Otwarte (nieprzyjęte i nieanulowane) zaproszenia placówki, najnowsze najpierw.

    Przeterminowane też są na liście (``is_expired``), żeby kierownik widział,
    komu wysłać zaproszenie ponownie.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, shelter_id: int) -> list[dict]:
        rows = self.connection.execute(
            text("""
                SELECT
                    i.id,
                    i.email,
                    i.is_manager,
                    i.created_at,
                    i.expires_at,
                    i.expires_at <= strftime('%Y-%m-%dT%H:%M:%SZ', 'now') AS is_expired
                FROM shelter_invitations AS i
                WHERE i.shelter_id = :shelter_id
                  AND i.accepted_at IS NULL
                  AND i.revoked_at IS NULL
                ORDER BY i.created_at DESC, i.id DESC
            """),
            {"shelter_id": shelter_id},
        ).mappings().all()
        return [dict(row) for row in rows]
