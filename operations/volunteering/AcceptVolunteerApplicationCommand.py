from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.volunteering import (
    ACCEPTANCE_NOTE,
    change_status,
    clean,
    ensure_shelter_writable,
    get_shelter_application,
)


class AcceptVolunteerApplicationCommand:
    """Akceptacja zgłoszenia (``Submitted`` / ``InContact`` → ``Accepted``) z instrukcjami + mail.

    Akceptacja w portalu nie zastępuje formalności placówki (BR-064).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, application_id: int, instructions: str) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        application = get_shelter_application(self.connection, shelter_id, application_id)
        instructions = clean(instructions, "Instrukcje dalszego postępowania", required=True)
        if application["status"] not in ("Submitted", "InContact"):
            raise BusinessRuleError("Zaakceptować można tylko zgłoszenie nowe lub w kontakcie.")

        change_status(
            self.connection, application, to_status="Accepted", author_id=actor_id,
            message=instructions, instructions=instructions,
        )
        queue_mail(
            application["contact_email"],
            "Twoje zgłoszenie wolontariackie zostało zaakceptowane",
            "volunteer_accepted.txt",
            name=application["contact_name"],
            shelter_name=application["shelter_name"],
            instructions=instructions,
            note=ACCEPTANCE_NOTE,
        )
