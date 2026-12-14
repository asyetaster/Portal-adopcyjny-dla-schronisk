from sqlalchemy.engine import Connection

from mailer import queue_mail
from operations.errors import BusinessRuleError
from operations.volunteering import (
    change_status,
    clean,
    ensure_shelter_writable,
    get_shelter_application,
)


class EndVolunteerCooperationCommand:
    """Zakończenie współpracy: ``Accepted`` → ``Ended`` z powodem + mail do osoby."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, application_id: int, reason: str) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        application = get_shelter_application(self.connection, shelter_id, application_id)
        reason = clean(reason, "Powód zakończenia współpracy", required=True)
        if application["status"] != "Accepted":
            raise BusinessRuleError("Zakończyć można tylko zaakceptowaną współpracę.")

        change_status(self.connection, application, to_status="Ended", author_id=actor_id, message=reason)
        queue_mail(
            application["contact_email"],
            "Współpraca wolontariacka została zakończona",
            "volunteer_ended.txt",
            name=application["contact_name"],
            shelter_name=application["shelter_name"],
            reason=reason,
        )
