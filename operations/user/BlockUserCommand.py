from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, reopen_animal_after_application_closed, queue_adoption_status_mail


class BlockUserCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, user_id: int, reason: str) -> None:
        """Blokuje aktywne konto (BR-048: powód jest wymagany).

        M5: zamyka aktywne zgłoszenia adopcyjne użytkownika.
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

        # Zamknij aktywne zgłoszenia adopcyjne użytkownika (R4)
        apps = self.connection.execute(
            text("""
                SELECT
                    a.id AS application_id, a.status, a.shelter_id,
                    a.contact_name, a.contact_email,
                    u.first_name AS applicant_first_name,
                    an.name AS animal_name, s.name AS shelter_name,
                    s.contact_email AS shelter_email
                FROM adoption_applications a
                JOIN animals an ON an.id = a.animal_id
                JOIN shelters s ON s.id = a.shelter_id
                LEFT JOIN users u ON u.id = a.applicant_id
                WHERE a.applicant_id = :user_id
                AND a.status IN ('Submitted', 'InContact')
            """),
            {"user_id": user_id},
        ).mappings().all()

        for app in apps:
            app_id = app["application_id"]
            self.connection.execute(
                text("""
                    UPDATE adoption_applications
                    SET status = 'ClosedWithoutAdoption',
                        closed_at = :closed_at,
                        updated_at = :updated_at
                    WHERE id = :app_id
                """),
                {"app_id": app_id, "closed_at": now_utc(), "updated_at": now_utc()},
            )
            reopened = reopen_animal_after_application_closed(self.connection, app_id)
            message = f"Konto kandydata zablokowane: {reason}"
            if reopened:
                message += " Zwierzę wróciło do statusu „Do adopcji”."
            record_event(
                self.connection,
                "adoption_application_events",
                app_id,
                "StatusChange",
                app["status"],
                "ClosedWithoutAdoption",
                message,
                None,  # system
            )
            mail_reason = "Zamknięcie nastąpiło w związku z blokadą konta."
            if reopened:
                mail_reason += " Zwierzę wróciło do statusu „Do adopcji”."
            queue_adoption_status_mail(
                app, status="ClosedWithoutAdoption", reason=mail_reason
            )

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
