from sqlalchemy import text
from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError, NotFoundError
from operations.volunteering import ACTIVE_STATUSES, change_status, clean


class WithdrawVolunteerApplicationCommand:
    """Użytkownik wycofuje własne aktywne zgłoszenie (BR-065). Historia zostaje."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, user_id: int, application_id: int, reason: str = "") -> None:
        row = self.connection.execute(
            text("""
                SELECT a.*, s.name AS shelter_name, s.contact_email AS shelter_email
                FROM volunteer_applications a
                JOIN shelters s ON s.id = a.shelter_id
                WHERE a.id = :id AND a.applicant_id = :user_id
            """),
            {"id": application_id, "user_id": user_id},
        ).mappings().first()
        if row is None:
            raise NotFoundError()
        application = dict(row)
        reason = clean(reason, "Powód", max_length=1000)
        if application["status"] not in ACTIVE_STATUSES:
            raise BusinessRuleError("Wycofać można tylko aktywne zgłoszenie.")

        change_status(self.connection, application, to_status="Withdrawn", author_id=user_id, message=reason)
        queue_mail(
            application["shelter_email"],
            f"Zgłoszenie wolontariackie wycofane: {application['contact_name']}",
            "volunteer_withdrawn.txt",
            shelter_name=application["shelter_name"],
            applicant_name=application["contact_name"],
            reason=reason,
        )
