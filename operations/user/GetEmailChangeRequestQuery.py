from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.user import hash_email_change_token


class GetEmailChangeRequestQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, token: str) -> dict | None:
        """Ważna (niewygasła, niepotwierdzona) prośba o zmianę e-maila albo None."""
        row = self.connection.execute(
            text("""
                SELECT
                    r.new_email,
                    r.expires_at,
                    u.email AS current_email,
                    u.first_name,
                    u.last_name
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

        return dict(row) if row is not None else None
