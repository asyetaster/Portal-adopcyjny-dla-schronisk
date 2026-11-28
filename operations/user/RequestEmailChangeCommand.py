import secrets

from sqlalchemy import text
from sqlalchemy.engine import Connection
from werkzeug.security import check_password_hash

from mailer import queue_mail
from operations.errors import BusinessRuleError, NotFoundError
from operations.user import (
    EMAIL_CHANGE_CONFIRM_PATH,
    EMAIL_CHANGE_VALID_HOURS,
    hash_email_change_token,
)


class RequestEmailChangeCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, *, email: str, current_password: str, base_url: str) -> str:
        """Prośba o zmianę e-maila z „Mój profil”. Wymaga obecnego hasła.

        Adres zmienia się dopiero po kliknięciu linku wysłanego na nowy adres
        (ConfirmEmailChangeCommand). ``base_url`` to adres serwisu, np.
        ``https://portal.example/``. Zwraca token (przydatne w CLI i testach).
        """
        row = self.connection.execute(
            text("""
                SELECT email, password_hash, first_name
                FROM users
                WHERE id = :id
                  AND status = 'Active'
                LIMIT 1
            """),
            {"id": user_id},
        ).mappings().first()

        if row is None:
            raise NotFoundError()

        if not check_password_hash(row["password_hash"], current_password):
            raise BusinessRuleError("Niepoprawne obecne hasło.")

        if email.lower() == row["email"].lower():
            raise BusinessRuleError("To jest Twój obecny adres e-mail.")

        taken = self.connection.execute(
            text("SELECT 1 FROM users WHERE email = :email AND id <> :id LIMIT 1"),
            {"email": email, "id": user_id},
        ).first()
        if taken is not None:
            raise BusinessRuleError("Konto z takim adresem e-mail już istnieje.")

        # Nowa prośba zastępuje poprzednią - stary link przestaje działać.
        self.connection.execute(
            text("""
                DELETE FROM email_change_requests
                WHERE user_id = :user_id
                  AND confirmed_at IS NULL
            """),
            {"user_id": user_id},
        )

        token = secrets.token_urlsafe(32)
        expires_at = self.connection.execute(
            text("""
                INSERT INTO email_change_requests (user_id, new_email, token_hash, expires_at)
                VALUES (
                    :user_id,
                    :email,
                    :token_hash,
                    strftime('%Y-%m-%dT%H:%M:%SZ', 'now', :valid_for)
                )
                RETURNING expires_at
            """),
            {
                "user_id": user_id,
                "email": email,
                "token_hash": hash_email_change_token(token),
                "valid_for": f"+{EMAIL_CHANGE_VALID_HOURS} hours",
            },
        ).scalar_one()

        confirm_url = base_url.rstrip("/") + EMAIL_CHANGE_CONFIRM_PATH + token
        queue_mail(
            email,
            "Potwierdź zmianę adresu e-mail",
            "email_change_confirm.txt",
            first_name=row["first_name"],
            new_email=email,
            confirm_url=confirm_url,
            expires_at=expires_at,
        )
        # Powiadomienie na dotychczasowy adres - na wypadek przejęcia konta.
        queue_mail(
            row["email"],
            "Prośba o zmianę adresu e-mail",
            "email_change_notice.txt",
            first_name=row["first_name"],
            new_email=email,
        )
        return token
