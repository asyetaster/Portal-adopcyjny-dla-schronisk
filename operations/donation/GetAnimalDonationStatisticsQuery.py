from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation.GetShelterDonationStatisticsQuery import donation_statistics, stats_public


class GetAnimalDonationStatisticsQuery:
    """Statystyki zwierzęcia: tylko wpłaty wskazujące to zwierzę (BR-059)."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self, animal_id: int, date_from: str = "", date_to: str = "", public_only: bool = True
    ) -> dict | None:
        shelter_id = self.connection.execute(
            text("SELECT shelter_id FROM animals WHERE id = :id"), {"id": animal_id}
        ).scalar_one_or_none()
        if shelter_id is None:
            return None
        if public_only and not stats_public(self.connection, shelter_id):
            return None
        return donation_statistics(
            self.connection, "d.animal_id = :animal_id", {"animal_id": animal_id},
            date_from, date_to,
        )
