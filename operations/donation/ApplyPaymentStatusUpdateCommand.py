from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.common import now_utc
from operations.donation import CONFIRMED_STATUSES, DONATION_STATUSES, REFUND_STATUSES
from operations.errors import BusinessRuleError, NotFoundError


class ApplyPaymentStatusUpdateCommand:
    """Zweryfikowane zdarzenie operatora → status wpłaty (BR-056, AC-024, AC-025, AC-028).

    - ``INSERT OR IGNORE`` do ``payment_events``: znane ``provider_event_id``
      kończy operację bez zmian (``"duplicate"``), więc powtórzone
      powiadomienie nie podwaja statystyk.
    - Spóźnione zdarzenie nie cofa statusu: ``Failed`` / ``Cancelled`` tylko
      z ``Pending``, zwrot tylko po potwierdzeniu i tylko w górę.
    - ``Succeeded`` wolno po ``Cancelled`` / ``Failed``: wygaszenie starej
      wpłaty (``ExpireStalePendingDonationsCommand``) działa tylko u nas,
      a pieniądze mogły już wpłynąć do operatora.
    - ``refunded_amount`` to skumulowana suma zwrotów; status zwrotu
      (część / całość) wynika z kwoty wpłaty, nie z tego, co podał operator.

    Zwraca ``"applied"``, ``"duplicate"`` albo ``"ignored"`` (zapisane, bez zmiany statusu).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        *,
        provider_event_id: str,
        provider_payment_id: str,
        status: str,
        refunded_amount: int,
        occurred_at: str,
    ) -> str:
        provider_event_id = provider_event_id.strip()
        if not provider_event_id:
            raise BusinessRuleError("Brak identyfikatora zdarzenia.")
        if status not in DONATION_STATUSES:
            raise BusinessRuleError(f"Nieznany status płatności: {status}.")
        occurred_at = occurred_at.strip() or now_utc()

        donation = self.connection.execute(
            text("""
                SELECT id, amount, status, refunded_amount, confirmed_at
                FROM donations WHERE provider_payment_id = :ppid
            """),
            {"ppid": provider_payment_id},
        ).mappings().first()
        if donation is None:
            raise NotFoundError("Nieznana płatność operatora.")

        if status in REFUND_STATUSES:
            if not 0 < refunded_amount <= donation["amount"]:
                raise BusinessRuleError("Kwota zwrotu spoza zakresu wpłaty.")
            status = "Refunded" if refunded_amount == donation["amount"] else "PartiallyRefunded"
        else:
            refunded_amount = 0

        inserted = self.connection.execute(
            text("""
                INSERT OR IGNORE INTO payment_events (
                    provider_event_id, donation_id, status, refunded_amount, occurred_at
                ) VALUES (:event_id, :donation_id, :status, :refunded, :occurred_at)
            """),
            {
                "event_id": provider_event_id,
                "donation_id": donation["id"],
                "status": status,
                "refunded": refunded_amount,
                "occurred_at": occurred_at,
            },
        )
        if inserted.rowcount == 0:
            return "duplicate"

        current = donation["status"]
        if status == "Succeeded" and current in ("Pending", "Failed", "Cancelled"):
            self._update(donation["id"], status="Succeeded", refunded=0, confirmed_at=occurred_at)
        elif status in ("Failed", "Cancelled") and current == "Pending":
            self._update(donation["id"], status=status, refunded=0, confirmed_at=None)
        elif (
            status in REFUND_STATUSES
            and current in CONFIRMED_STATUSES
            and refunded_amount > donation["refunded_amount"]
        ):
            self._update(donation["id"], status=status, refunded=refunded_amount, confirmed_at=None)
        else:
            return "ignored"
        return "applied"

    def _update(self, donation_id: int, *, status: str, refunded: int, confirmed_at: str | None):
        self.connection.execute(
            text("""
                UPDATE donations SET
                    status = :status,
                    refunded_amount = MAX(refunded_amount, :refunded),
                    confirmed_at = COALESCE(confirmed_at, :confirmed_at),
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
            """),
            {"id": donation_id, "status": status, "refunded": refunded, "confirmed_at": confirmed_at},
        )
