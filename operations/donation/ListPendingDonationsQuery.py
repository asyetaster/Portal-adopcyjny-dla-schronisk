from sqlalchemy import text
from sqlalchemy.engine import Connection


class ListPendingDonationsQuery:
    """Wpłaty ``Pending`` z płatnością u operatora, starsze niż ``older_than_minutes``.

    Dla ``python -m payments.sync``: odpytuje operatora o te płatności,
    gdy powiadomienia nie dochodzą (np. brak publicznego adresu webhooka).
    Zwraca też potwierdzone wpłaty z ostatnich ``refund_window_days`` dni,
    żeby wychwycić zwroty bez powiadomienia.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, older_than_minutes: int = 1, limit: int = 50, refund_window_days: int = 7) -> dict:
        rows = self.connection.execute(
            text("""
                SELECT id, provider_payment_id, status
                FROM donations
                WHERE provider_payment_id IS NOT NULL
                  AND (
                    (status = 'Pending'
                     AND created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', :pending_offset))
                    OR (status IN ('Succeeded', 'PartiallyRefunded')
                     AND confirmed_at >= strftime('%Y-%m-%dT%H:%M:%SZ', 'now', :refund_offset))
                  )
                ORDER BY created_at
                LIMIT :limit
            """),
            {
                "pending_offset": f"-{max(older_than_minutes, 0)} minutes",
                "refund_offset": f"-{max(refund_window_days, 0)} days",
                "limit": limit,
            },
        ).mappings().all()
        return {"items": [dict(r) for r in rows]}
