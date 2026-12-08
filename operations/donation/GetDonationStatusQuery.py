from sqlalchemy import text
from sqlalchemy.engine import Connection

DONATION_DETAILS_SQL = """
    SELECT
        d.id, d.user_id, d.shelter_id, d.animal_id, d.amount, d.status,
        d.refunded_amount, d.provider_payment_id, d.recipient_name, d.terms_version,
        d.created_at, d.confirmed_at, d.updated_at,
        s.name AS shelter_name, a.name AS animal_name
    FROM donations d
    JOIN shelters s ON s.id = d.shelter_id
    LEFT JOIN animals a ON a.id = d.animal_id
"""


class GetDonationStatusQuery:
    """Wpłata zalogowanego użytkownika; cudza albo nieistniejąca daje ``None``."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, donation_id: int) -> dict | None:
        row = self.connection.execute(
            text(f"{DONATION_DETAILS_SQL} WHERE d.id = :id AND d.user_id = :user_id"),
            {"id": donation_id, "user_id": user_id},
        ).mappings().first()
        return dict(row) if row else None
