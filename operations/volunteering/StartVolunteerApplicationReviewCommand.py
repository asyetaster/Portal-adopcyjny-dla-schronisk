from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.volunteering import (
    change_status,
    clean,
    ensure_shelter_writable,
    get_shelter_application,
)


class StartVolunteerApplicationReviewCommand:
    """Pracownik rozpoczyna kontakt: ``Submitted`` → ``InContact`` (BR-064) + mail do osoby."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, application_id: int, message: str = "") -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        application = get_shelter_application(self.connection, shelter_id, application_id)
        message = clean(message, "Wiadomość")
        if application["status"] != "Submitted":
            raise BusinessRuleError("Kontakt można rozpocząć tylko dla nowego zgłoszenia.")

        change_status(self.connection, application, to_status="InContact", author_id=actor_id, message=message)
        queue_mail(
            application["contact_email"],
            "Twoje zgłoszenie wolontariackie: placówka się z Tobą kontaktuje",
            "volunteer_in_contact.txt",
            name=application["contact_name"],
            shelter_name=application["shelter_name"],
            message=message,
        )
