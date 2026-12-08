from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation.GetDonationStatusQuery import DONATION_DETAILS_SQL


class GetDonationForAdminQuery:
    """Admin: szczegóły wpłaty z historią zdarzeń operatora. ``None``, gdy nie istnieje."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, donation_id: int) -> dict | None:
        row = self.connection.execute(
            text(f"{DONATION_DETAILS_SQL} WHERE d.id = :id"), {"id": donation_id}
        ).mappings().first()
        if row is None:
            return None
        donation = dict(row)
        events = self.connection.execute(
            text("""
                SELECT provider_event_id, status, refunded_amount, occurred_at, received_at
                FROM payment_events WHERE donation_id = :id
                ORDER BY received_at, id
            """),
            {"id": donation_id},
        ).mappings().all()
        donation["events"] = [dict(e) for e in events]
        return donation
