from sqlalchemy.engine import Connection

from operations.pagination import paginate
from operations.volunteering import STATUSES, forms_from_json


class ListMyVolunteerApplicationsQuery:
    """Własne zgłoszenia wolontariackie użytkownika, najnowsze najpierw (BR-066)."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, status: str = "", page: int = 1, limit: int = 20) -> dict:
        where = "a.applicant_id = :user_id"
        params: dict = {"user_id": user_id}
        if status in STATUSES:
            where += " AND a.status = :status"
            params["status"] = status
        result = paginate(
            self.connection,
            count_sql=f"SELECT COUNT(*) FROM volunteer_applications a WHERE {where}",
            items_sql=f"""
                SELECT
                    a.id, a.shelter_id, a.status, a.preferred_forms, a.submitted_at,
                    a.updated_at, s.name AS shelter_name
                FROM volunteer_applications a
                JOIN shelters s ON s.id = a.shelter_id
                WHERE {where}
                ORDER BY a.submitted_at DESC, a.id DESC
            """,
            params=params,
            page=page,
            limit=limit,
        )
        for item in result["items"]:
            item["forms"] = forms_from_json(item.pop("preferred_forms"))
        return result
