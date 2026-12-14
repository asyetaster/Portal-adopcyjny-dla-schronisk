from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.volunteering import (
    ACTIVE_STATUSES,
    add_event,
    clean,
    ensure_shelter_writable,
    get_shelter_application,
)


class SendVolunteerApplicationMessageCommand:
    """Wiadomość pracownika do osoby zgłaszającej się (zdarzenie ``Message`` + mail)."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, application_id: int, message: str) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        application = get_shelter_application(self.connection, shelter_id, application_id)
        message = clean(message, "Wiadomość", required=True)
        if application["status"] not in ACTIVE_STATUSES:
            raise BusinessRuleError("Wiadomość można wysłać tylko do aktywnego zgłoszenia.")

        add_event(self.connection, application_id, type="Message", author_id=actor_id, message=message)
        queue_mail(
            application["contact_email"],
            f"Wiadomość od placówki „{application['shelter_name']}”",
            "volunteer_message.txt",
            name=application["contact_name"],
            shelter_name=application["shelter_name"],
            message=message,
        )
