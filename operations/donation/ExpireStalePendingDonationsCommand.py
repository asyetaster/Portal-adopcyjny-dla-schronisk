from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError


class ExpireStalePendingDonationsCommand:
    """R10: wpłaty ``Pending`` starsze niż ``older_than_hours`` → ``Cancelled``.

    Tylko u nas: jeśli operator potwierdzi płatność później, ``Succeeded``
    i tak zostanie przyjęte (patrz ``ApplyPaymentStatusUpdateCommand``).
    Uruchamianie: ``python test.py ExpireStalePendingDonationsCommand`` (cron).
    Zwraca liczbę wygaszonych wpłat.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, older_than_hours: int = 24) -> int:
        if older_than_hours < 1:
            raise BusinessRuleError("older_than_hours musi być dodatnie.")
        result = self.connection.execute(
            text("""
                UPDATE donations SET
                    status = 'Cancelled',
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE status = 'Pending'
                  AND created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', :offset)
            """),
            {"offset": f"-{older_than_hours} hours"},
        )
        return result.rowcount
