from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError


class SetDonationProviderPaymentCommand:
    """Zapisuje id płatności u operatora. Route woła go zaraz po utworzeniu płatności."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, donation_id: int, provider_payment_id: str) -> None:
        provider_payment_id = provider_payment_id.strip()
        if not provider_payment_id:
            raise BusinessRuleError("Brak identyfikatora płatności operatora.")
        result = self.connection.execute(
            text("""
                UPDATE donations SET
                    provider_payment_id = :ppid,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id AND status = 'Pending' AND provider_payment_id IS NULL
            """),
            {"id": donation_id, "ppid": provider_payment_id},
        )
        if result.rowcount == 0:
            raise BusinessRuleError("Ta wpłata ma już przypisaną płatność.")
