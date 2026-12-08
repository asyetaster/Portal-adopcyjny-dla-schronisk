from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.animal import ensure_shelter_writable
from operations.errors import NotFoundError


class SetShelterDonationStatisticsVisibilityCommand:
    """Panel: czy profil placówki i karty pokazują statystyki wsparcia (BR-059)."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, public: bool) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        result = self.connection.execute(
            text("""
                UPDATE donation_settings SET
                    stats_public = :public,
                    updated_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
            """),
            {"public": int(bool(public)), "actor_id": actor_id, "shelter_id": shelter_id},
        )
        if result.rowcount == 0:
            raise NotFoundError("Najpierw zapisz ustawienia wpłat.")
