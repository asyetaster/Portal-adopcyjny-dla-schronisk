from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, reopen_animal_after_application_closed, queue_adoption_status_mail


class WithdrawAdoptionApplicationCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        user_id: int,
        application_id: int,
        reason: str = "",
    ) -> None:
        """Kandydat wycofuje własne zgłoszenie."""
        # Pobierz zgłoszenie i sprawdź uprawnienia
        row = self.connection.execute(
            text("""
                SELECT
                    a.id AS application_id, a.status, a.applicant_id, a.shelter_id,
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
        if row["applicant_id"] != user_id:
            raise BusinessRuleError("Nie możesz wycofać cudzego zgłoszenia.")
        if row["status"] not in ("Submitted", "InContact"):
            raise BusinessRuleError("Można wycofać tylko otwarte zgłoszenie.")

        from_status = row["status"]

        # Zmień status na Withdrawn
        self.connection.execute(
            text("""
                UPDATE adoption_applications
                SET status = 'Withdrawn',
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

        # Jeśli to zgłoszenie było wybranym kandydatem w procesie adopcyjnym,
        # zwierzę wraca do katalogu - inaczej zostałoby zawieszone w statusie
        # AdoptionInProgress bez aktywnego zgłoszenia.
        reopened = reopen_animal_after_application_closed(self.connection, application_id)
        event_message = reason.strip()
        if reopened:
            suffix = "Zwierzę wróciło do statusu „Do adopcji”."
            event_message = f"{event_message} {suffix}".strip()

        # Zdarzenie StatusChange
        record_event(
            self.connection,
            "adoption_application_events",
            application_id,
            "StatusChange",
            from_status,
            "Withdrawn",
            event_message,
            user_id,
        )

        # Mail do placówki o wycofaniu zgłoszenia (bez ankiety kandydata).
        queue_adoption_status_mail(row, audience="shelter", status="Withdrawn")