from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation.ListShelterDonationsQuery import date_conditions

# BR-059: tylko potwierdzone, pomniejszone o zwroty; całkowicie zwrócone
# nie liczą się ani do kwoty, ani do liczby wpłat, ani do wspierających.
STATISTICS_SQL = """
    SELECT
        COALESCE(SUM(d.amount - d.refunded_amount), 0) AS total,
        COUNT(*)                                       AS donations_count,
        COUNT(DISTINCT d.user_id)                      AS supporters_count
    FROM donations d
    WHERE {where}
      AND d.status IN ('Succeeded', 'PartiallyRefunded')
"""


def donation_statistics(connection, where: str, params: dict, date_from: str, date_to: str) -> dict:
    conditions = [where] + date_conditions("d.confirmed_at", date_from, date_to, params)
    row = connection.execute(
        text(STATISTICS_SQL.format(where=" AND ".join(conditions))), params
    ).mappings().one()
    return dict(row)


def stats_public(connection, shelter_id: int) -> bool:
    return bool(connection.execute(
        text("SELECT stats_public FROM donation_settings WHERE shelter_id = :id"),
        {"id": shelter_id},
    ).scalar_one_or_none())


class GetShelterDonationStatisticsQuery:
    """Statystyki placówki: wsparcie ogólne i zwierząt razem (BR-059).

    ``public_only`` (profil publiczny) i ukryte statystyki → ``None``.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self, shelter_id: int, date_from: str = "", date_to: str = "", public_only: bool = True
    ) -> dict | None:
        if public_only and not stats_public(self.connection, shelter_id):
            return None
        return donation_statistics(
            self.connection, "d.shelter_id = :shelter_id", {"shelter_id": shelter_id},
            date_from, date_to,
        )
