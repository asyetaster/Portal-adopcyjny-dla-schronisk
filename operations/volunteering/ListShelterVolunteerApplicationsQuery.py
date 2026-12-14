from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.pagination import paginate
from operations.volunteering import STATUSES, forms_from_json


class ListShelterVolunteerApplicationsQuery:
    """Zgłoszenia wolontariackie skierowane do placówki (panel).

    Zawsze filtruje po ``shelter_id`` (BR-049). Zwraca też licznik nowych
    zgłoszeń (``new_count``) do plakietki w menu panelu.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, shelter_id: int, status: str = "", page: int = 1, limit: int = 20) -> dict:
        where = "a.shelter_id = :shelter_id"
        params: dict = {"shelter_id": shelter_id}
        if status in STATUSES:
            where += " AND a.status = :status"
            params["status"] = status
        result = paginate(
            self.connection,
            count_sql=f"SELECT COUNT(*) FROM volunteer_applications a WHERE {where}",
            items_sql=f"""
                SELECT
                    a.id, a.status, a.preferred_forms, a.contact_name, a.contact_email,
                    a.submitted_at, a.updated_at
                FROM volunteer_applications a
                WHERE {where}
                ORDER BY a.submitted_at DESC, a.id DESC
            """,
            params=params,
            page=page,
            limit=limit,
        )
        for item in result["items"]:
            item["forms"] = forms_from_json(item.pop("preferred_forms"))
        result["new_count"] = self.connection.execute(
            text("""
                SELECT COUNT(*) FROM volunteer_applications
                WHERE shelter_id = :shelter_id AND status = 'Submitted'
            """),
            {"shelter_id": shelter_id},
        ).scalar_one()
        return result
