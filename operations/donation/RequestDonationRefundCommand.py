from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation import CONFIRMED_STATUSES, format_pln
from operations.errors import BusinessRuleError, NotFoundError


class RequestDonationRefundCommand:
    """Admin: sprawdza, czy można zlecić zwrot ``amount`` groszy. Zwraca ``provider_payment_id``.

    Niczego nie zmienia: zwrot zleca route u operatora, a status wpłaty
    zmienia dopiero potwierdzenie operatora (``ApplyPaymentStatusUpdateCommand``).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, donation_id: int, amount: int) -> str:
        is_admin = self.connection.execute(
            text("SELECT is_admin FROM users WHERE id = :id"), {"id": actor_id}
        ).scalar_one_or_none()
        if not is_admin:
            raise BusinessRuleError("Zwrot może zlecić tylko administrator.")

        donation = self.connection.execute(
            text("""
                SELECT amount, refunded_amount, status, provider_payment_id
                FROM donations WHERE id = :id
            """),
            {"id": donation_id},
        ).mappings().first()
        if donation is None:
            raise NotFoundError()
        if donation["status"] not in CONFIRMED_STATUSES or not donation["provider_payment_id"]:
            raise BusinessRuleError("Zwrócić można tylko potwierdzoną wpłatę.")

        available = donation["amount"] - donation["refunded_amount"]
        if available <= 0:
            raise BusinessRuleError("Wpłata została już zwrócona w całości.")
        if not 0 < amount <= available:
            raise BusinessRuleError(f"Kwota zwrotu: od 0,01 zł do {format_pln(available)}.")
        return donation["provider_payment_id"]
