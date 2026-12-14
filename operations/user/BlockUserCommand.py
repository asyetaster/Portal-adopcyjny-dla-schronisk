from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.volunteering import ACTIVE_STATUSES, change_status


class BlockUserCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, user_id: int, reason: str) -> None:
        """Blokuje aktywne konto (BR-048: powód jest wymagany).

        Zmienia ``users`` i zamyka aktywne zgłoszenia wolontariackie osoby (R4, M6;
        status ``Withdrawn``, wpis w historii bez maila). Zgłoszenia adopcyjne
        i na spacery dojdą w M5 i M7.
        """
        reason = reason.strip()
        if not reason:
            raise BusinessRuleError("Podaj powód blokady.")

        if actor_id == user_id:
            raise BusinessRuleError("Nie możesz zablokować własnego konta.")

        status = self.connection.execute(
            text("SELECT status FROM users WHERE id = :id"),
            {"id": user_id},
        ).scalar_one_or_none()

        if status is None:
            raise NotFoundError()
        if status != "Active":
            raise BusinessRuleError("Można zablokować tylko aktywne konto.")

        self.connection.execute(
            text("""
                UPDATE users
                SET
                    status = 'Blocked',
                    blocked_reason = :reason,
                    blocked_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    blocked_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
            """),
            {"id": user_id, "reason": reason, "actor_id": actor_id},
        )

        active = self.connection.execute(
            text(f"""
                SELECT * FROM volunteer_applications
                WHERE applicant_id = :id
                  AND status IN ({", ".join(f"'{s}'" for s in ACTIVE_STATUSES)})
            """),
            {"id": user_id},
        ).mappings().all()
        for application in active:
            change_status(
                self.connection, dict(application), to_status="Withdrawn", author_id=actor_id,
                message="Zgłoszenie zamknięte w związku z zablokowaniem konta.",
            )
