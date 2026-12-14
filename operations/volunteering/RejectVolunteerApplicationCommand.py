from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.volunteering import (
    change_status,
    clean,
    ensure_shelter_writable,
    get_shelter_application,
)


class RejectVolunteerApplicationCommand:
    """Odrzucenie zgłoszenia nowego lub w kontakcie; powód trafia do historii i maila."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, application_id: int, reason: str) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        application = get_shelter_application(self.connection, shelter_id, application_id)
        reason = clean(reason, "Powód odrzucenia", required=True)
        if application["status"] not in ("Submitted", "InContact"):
            raise BusinessRuleError("Odrzucić można tylko zgłoszenie nowe lub w kontakcie.")

        change_status(self.connection, application, to_status="Rejected", author_id=actor_id, message=reason)
        queue_mail(
            application["contact_email"],
            "Twoje zgłoszenie wolontariackie zostało odrzucone",
            "volunteer_rejected.txt",
            name=application["contact_name"],
            shelter_name=application["shelter_name"],
            reason=reason,
        )
