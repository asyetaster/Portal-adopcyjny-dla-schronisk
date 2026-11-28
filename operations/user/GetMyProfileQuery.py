from sqlalchemy import text
from sqlalchemy.engine import Connection


class GetMyProfileQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int) -> dict | None:
        """Dane do strony „Mój profil” (z oczekującą zmianą e-maila). None, gdy brak użytkownika."""
        row = self.connection.execute(
            text("""
                SELECT
                    u.id,
                    u.email,
                    u.first_name,
                    u.last_name,
                    u.phone,
                    u.created_at,
                    r.new_email  AS pending_email,
                    r.expires_at AS pending_email_expires_at
                FROM users AS u
                LEFT JOIN email_change_requests AS r
                    ON r.user_id = u.id
                   AND r.confirmed_at IS NULL
                   AND r.expires_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE u.id = :id
                LIMIT 1
            """),
            {"id": user_id},
        ).mappings().first()

        return dict(row) if row is not None else None
