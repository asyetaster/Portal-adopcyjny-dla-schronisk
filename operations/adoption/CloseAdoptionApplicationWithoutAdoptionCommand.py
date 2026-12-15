from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, reopen_animal_after_application_closed, queue_adoption_status_mail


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
                SELECT
                    a.id AS application_id, a.status, a.shelter_id, a.applicant_id,
                    a.contact_name, a.contact_email,
                    u.first_name AS applicant_first_name,
                    an.name AS animal_name, s.name AS shelter_name,
                    s.contact_email AS shelter_email
                FROM adoption_applications a
                JOIN animals an ON an.id = a.animal_id
                JOIN shelters s ON s.id = a.shelter_id
                LEFT JOIN users u ON u.id = a.applicant_id
                WHERE a.id = :application_id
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

        # Mail do kandydata o zamknięciu zgłoszenia wraz z powodem podanym
        # przez placówkę (bez ankiety/profilu kandydata).
        queue_adoption_status_mail(row, status="ClosedWithoutAdoption", reason=reason)