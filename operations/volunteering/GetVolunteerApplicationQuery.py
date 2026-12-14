from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.volunteering import ACTIVE_STATUSES, forms_from_json


class GetVolunteerApplicationQuery:
    """Zgłoszenie z historią zdarzeń albo ``None``.

    Dostęp zawęża ``user_id`` (właściciel zgłoszenia) lub ``shelter_id``
    (pracownik placówki). Trasy zawsze podają jedno z nich; ``0`` oznacza
    „bez zawężenia” (tylko konsola).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, application_id: int, user_id: int = 0, shelter_id: int = 0) -> dict | None:
        where = "a.id = :id"
        params: dict = {"id": application_id}
        if user_id:
            where += " AND a.applicant_id = :user_id"
            params["user_id"] = user_id
        if shelter_id:
            where += " AND a.shelter_id = :shelter_id"
            params["shelter_id"] = shelter_id

        row = self.connection.execute(
            text(f"""
                SELECT
                    a.*, s.name AS shelter_name, s.status AS shelter_status
                FROM volunteer_applications a
                JOIN shelters s ON s.id = a.shelter_id
                WHERE {where}
            """),
            params,
        ).mappings().first()
        if row is None:
            return None

        application = dict(row)
        application["forms"] = forms_from_json(application.pop("preferred_forms"))
        application["is_active"] = application["status"] in ACTIVE_STATUSES
        application["events"] = [
            dict(e)
            for e in self.connection.execute(
                text("""
                    SELECT
                        e.id, e.type, e.from_status, e.to_status, e.message, e.created_at,
                        e.author_id, u.first_name || ' ' || u.last_name AS author_name
                    FROM volunteer_application_events e
                    LEFT JOIN users u ON u.id = e.author_id
                    WHERE e.application_id = :id
                    ORDER BY e.created_at, e.id
                """),
                {"id": application_id},
            ).mappings().all()
        ]
        return application
