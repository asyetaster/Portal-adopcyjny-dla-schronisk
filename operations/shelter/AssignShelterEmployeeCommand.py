import re
import secrets

from sqlalchemy import text
from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.shelter import (
    SHELTER_INVITATION_PATH,
    SHELTER_INVITATION_VALID_DAYS,
    get_shelter_status,
    hash_invitation_token,
)

MAX_EMAIL_LENGTH = 254
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class AssignShelterEmployeeCommand:
    """Kierownik dodaje pracownika po e-mailu.

    - aktywne konto o tym adresie → od razu trafia do personelu,
    - konto zablokowane / zanonimizowane → błąd,
    - brak konta → zaproszenie z linkiem do rejestracji (mail); po założeniu
      konta z tego linku osoba trafia do personelu (RegisterUserCommand).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        *,
        actor_id: int,
        shelter_id: int,
        email: str,
        is_manager: bool = False,
        base_url: str = "",
    ) -> dict:
        """Zwraca ``{"status": "assigned", "user_id": ...}`` albo
        ``{"status": "invited", "invitation_id": ..., "token": ...}``.

        ``base_url`` to adres serwisu (np. ``https://portal.example/``) do linku
        w zaproszeniu; pusty daje link względny (CLI, dane demo).
        """
        if get_shelter_status(self.connection, shelter_id) == "Blocked":
            raise BusinessRuleError("Placówka jest zablokowana — panel działa tylko do odczytu.")

        email = email.strip()
        if len(email) > MAX_EMAIL_LENGTH or not EMAIL_PATTERN.fullmatch(email):
            raise BusinessRuleError("Podaj poprawny adres e-mail.")

        user = self.connection.execute(
            text("SELECT id, status FROM users WHERE email = :email"),
            {"email": email},
        ).mappings().first()

        if user is None:
            return self._invite(
                actor_id=actor_id,
                shelter_id=shelter_id,
                email=email,
                is_manager=is_manager,
                base_url=base_url,
            )

        if user["status"] != "Active":
            raise BusinessRuleError("Konto o tym adresie e-mail nie jest aktywne.")

        exists = self.connection.execute(
            text("""
                SELECT 1 FROM shelter_employees
                WHERE shelter_id = :shelter_id AND user_id = :user_id
            """),
            {"shelter_id": shelter_id, "user_id": user["id"]},
        ).first()
        if exists:
            raise BusinessRuleError("Ta osoba już pracuje w tej placówce.")

        self.connection.execute(
            text("""
                INSERT INTO shelter_employees (shelter_id, user_id, is_manager, assigned_by)
                VALUES (:shelter_id, :user_id, :is_manager, :actor_id)
            """),
            {
                "shelter_id": shelter_id,
                "user_id": user["id"],
                "is_manager": int(is_manager),
                "actor_id": actor_id,
            },
        )
        return {"status": "assigned", "user_id": user["id"]}

    def _invite(
        self,
        *,
        actor_id: int,
        shelter_id: int,
        email: str,
        is_manager: bool,
        base_url: str,
    ) -> dict:
        # Ponowne zaproszenie zastępuje poprzednie - stary link przestaje działać.
        self.connection.execute(
            text("""
                UPDATE shelter_invitations
                SET revoked_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
                  AND email = :email
                  AND accepted_at IS NULL
                  AND revoked_at IS NULL
            """),
            {"shelter_id": shelter_id, "email": email},
        )

        token = secrets.token_urlsafe(32)
        row = self.connection.execute(
            text("""
                INSERT INTO shelter_invitations
                    (shelter_id, email, is_manager, invited_by, token_hash, expires_at)
                VALUES (
                    :shelter_id,
                    :email,
                    :is_manager,
                    :actor_id,
                    :token_hash,
                    strftime('%Y-%m-%dT%H:%M:%SZ', 'now', :valid_for)
                )
                RETURNING id, expires_at
            """),
            {
                "shelter_id": shelter_id,
                "email": email,
                "is_manager": int(is_manager),
                "actor_id": actor_id,
                "token_hash": hash_invitation_token(token),
                "valid_for": f"+{SHELTER_INVITATION_VALID_DAYS} days",
            },
        ).mappings().one()

        context = self.connection.execute(
            text("""
                SELECT s.name AS shelter_name, u.first_name, u.last_name
                FROM shelters AS s, users AS u
                WHERE s.id = :shelter_id AND u.id = :actor_id
            """),
            {"shelter_id": shelter_id, "actor_id": actor_id},
        ).mappings().one()

        queue_mail(
            email,
            f"Zaproszenie do personelu placówki „{context['shelter_name']}”",
            "shelter_invitation.txt",
            shelter_name=context["shelter_name"],
            inviter_name=f"{context['first_name']} {context['last_name']}",
            role="kierownik" if is_manager else "pracownik",
            register_url=base_url.rstrip("/") + SHELTER_INVITATION_PATH + token,
            expires_at=row["expires_at"],
        )
        return {"status": "invited", "invitation_id": row["id"], "token": token}
