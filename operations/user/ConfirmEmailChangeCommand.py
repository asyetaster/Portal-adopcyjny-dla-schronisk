from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.user import hash_email_change_token

INVALID_LINK_MESSAGE = (
    "Link potwierdzający jest nieprawidłowy, wygasł albo został już użyty."
)


class ConfirmEmailChangeCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, token: str) -> str:
        """Potwierdza zmianę e-maila tokenem z linku. Zwraca nowy adres.

        Nie wymaga zalogowania - uprawnieniem jest sam token.
        """
        row = self.connection.execute(
            text("""
                SELECT r.id, r.user_id, r.new_email
                FROM email_change_requests AS r
                JOIN users AS u ON u.id = r.user_id
                WHERE r.token_hash = :token_hash
                  AND r.confirmed_at IS NULL
                  AND r.expires_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                  AND u.status = 'Active'
                LIMIT 1
            """),
            {"token_hash": hash_email_change_token(token)},
        ).mappings().first()

        if row is None:
            raise NotFoundError(INVALID_LINK_MESSAGE)

        # Adres mógł zostać zajęty po wysłaniu prośby.
        taken = self.connection.execute(
            text("SELECT 1 FROM users WHERE email = :email AND id <> :id LIMIT 1"),
            {"email": row["new_email"], "id": row["user_id"]},
        ).first()
        if taken is not None:
            raise BusinessRuleError(
                "Konto z takim adresem e-mail już istnieje. Zmiana nie jest możliwa."
            )

        self.connection.execute(
            text("""
                UPDATE users
                SET
                    email = :email,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
            """),
            {"id": row["user_id"], "email": row["new_email"]},
        )
        self.connection.execute(
            text("""
                UPDATE email_change_requests
                SET confirmed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
            """),
            {"id": row["id"]},
        )
        return row["new_email"]
