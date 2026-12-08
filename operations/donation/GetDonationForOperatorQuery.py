from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation.GetDonationStatusQuery import DONATION_DETAILS_SQL


class GetDonationForOperatorQuery:
    """Fałszywy operator: wpłata po ``provider_payment_id`` + ostatnie zdarzenie.

    ``last_event`` pozwala „wysłać ponownie” to samo powiadomienie (AC-025).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, provider_payment_id: str) -> dict | None:
        row = self.connection.execute(
            text(f"{DONATION_DETAILS_SQL} WHERE d.provider_payment_id = :ppid"),
            {"ppid": provider_payment_id},
        ).mappings().first()
        if row is None:
            return None
        donation = dict(row)
        last = self.connection.execute(
            text("""
                SELECT provider_event_id, status, refunded_amount, occurred_at
                FROM payment_events WHERE donation_id = :id
                ORDER BY id DESC LIMIT 1
            """),
            {"id": donation["id"]},
        ).mappings().first()
        donation["last_event"] = dict(last) if last else None
        return donation
