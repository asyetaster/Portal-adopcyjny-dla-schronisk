from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, queue_adoption_message_mail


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

        # Mail do kandydata tylko z powiadomieniem/linkiem - bez treści
        # wiadomości i bez ankiety (BR-043).
        queue_adoption_message_mail(row)