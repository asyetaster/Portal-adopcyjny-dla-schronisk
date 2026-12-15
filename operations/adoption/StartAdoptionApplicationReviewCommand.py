from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event


class StartAdoptionApplicationReviewCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        application_id: int,
        message: str = "",
    ) -> None:
        """Rozpoczyna kontakt z kandydatem: Submitted -> InContact."""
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
        if row["status"] != "Submitted":
            raise BusinessRuleError("Można rozpocząć kontakt tylko z nowym zgłoszeniem (Submitted).")

        # Zmień status
        self.connection.execute(
            text("""
                UPDATE adoption_applications
                SET status = 'InContact',
                    updated_at = :updated_at
                WHERE id = :application_id
            """),
            {"application_id": application_id, "updated_at": now_utc()},
        )

        # Zdarzenie StatusChange
        record_event(
            self.connection,
            "adoption_application_events",
            application_id,
            "StatusChange",
            "Submitted",
            "InContact",
            message,
            actor_id,
        )

        # Placeholder na mail - queue_mail()