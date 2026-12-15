from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, reopen_animal_after_application_closed


class CloseAdoptionApplicationWithoutAdoptionCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        application_id: int,
        reason: str,
    ) -> None:
        """Placówka zamyka zgłoszenie bez adopcji."""
        reason = reason.strip()
        if not reason:
            raise BusinessRuleError("Podaj powód zamknięcia zgłoszenia.")

        # Pobierz zgłoszenie i sprawdź uprawnienia
        row = self.connection.execute(
            text("""
                SELECT id, status, shelter_id, applicant_id
                FROM adoption_applications
                WHERE id = :application_id
            """),
            {"application_id": application_id},
        ).mappings().first()

        if row is None:
            raise NotFoundError()
        if row["shelter_id"] != shelter_id:
            raise BusinessRuleError("Brak uprawnień do tego zgłoszenia.")
        if row["status"] not in ("Submitted", "InContact"):
            raise BusinessRuleError("Można zamknąć tylko otwarte zgłoszenie.")

        from_status = row["status"]

        # Zmień status na ClosedWithoutAdoption
        self.connection.execute(
            text("""
                UPDATE adoption_applications
                SET status = 'ClosedWithoutAdoption',
                    closed_at = :closed_at,
                    updated_at = :updated_at
                WHERE id = :application_id
            """),
            {
                "application_id": application_id,
                "closed_at": now_utc(),
                "updated_at": now_utc(),
            },
        )

        # Jeśli zamknięto zgłoszenie wybranego kandydata, proces się kończy:
        # zwierzę wraca do statusu Available zamiast wisieć w AdoptionInProgress.
        reopened = reopen_animal_after_application_closed(self.connection, application_id)
        if reopened:
            reason = f"{reason} Zwierzę wróciło do statusu „Do adopcji”."

        # Zdarzenie StatusChange
        record_event(
            self.connection,
            "adoption_application_events",
            application_id,
            "StatusChange",
            from_status,
            "ClosedWithoutAdoption",
            reason,
            actor_id,
        )

        # Placeholder na mail - queue_mail()