from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, queue_adoption_status_mail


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

        # Mail o zmianie statusu; opcjonalna wiadomość pracownika nie trafia
        # do maila - kandydat widzi ją w historii po zalogowaniu.
        queue_adoption_status_mail(row, status="InContact")