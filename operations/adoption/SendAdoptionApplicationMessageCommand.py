from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event


class SendAdoptionApplicationMessageCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        application_id: int,
        message: str,
    ) -> None:
        """Wysyła wiadomość do kandydata w ramach zgłoszenia."""
        message = message.strip()
        if not message:
            raise BusinessRuleError("Wiadomość nie może być pusta.")

        # Pobierz zgłoszenie i sprawdź uprawnienia
        row = self.connection.execute(
            text("""
                SELECT id, status, shelter_id, applicant_id, contact_email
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
            raise BusinessRuleError("Nie można wysłać wiadomości do zakończonego zgłoszenia.")

        # Zdarzenie Message (bez zmiany statusu)
        record_event(
            self.connection,
            "adoption_application_events",
            application_id,
            "Message",
            None,
            None,
            message,
            actor_id,
        )

        # Placeholder na mail - queue_mail()