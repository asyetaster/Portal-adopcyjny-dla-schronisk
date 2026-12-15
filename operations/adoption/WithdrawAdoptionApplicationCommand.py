from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, reopen_animal_after_application_closed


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
                SELECT id, status, applicant_id, shelter_id
                FROM adoption_applications
                WHERE id = :application_id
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

        # Placeholder na mail - queue_mail() 