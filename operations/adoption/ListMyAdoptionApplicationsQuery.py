from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.pagination import paginate


class ListMyAdoptionApplicationsQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        user_id: int,
        status: str = "",
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """Lista zgłoszeń adopcyjnych zalogowanego użytkownika."""
        params = {"user_id": user_id}
        where = "WHERE a.applicant_id = :user_id"
        if status:
            where += " AND a.status = :status"
            params["status"] = status

        count_sql = f"SELECT COUNT(*) FROM adoption_applications a {where}"
        items_sql = f"""
            SELECT
                a.id, a.animal_id, a.shelter_id, a.applicant_id, a.status,
                a.message, a.contact_name, a.contact_email, a.contact_phone,
                a.submitted_at, a.closed_at, a.updated_at,
                an.name AS animal_name, an.species, an.status AS animal_status,
                s.name AS shelter_name
            FROM adoption_applications a
            JOIN animals an ON an.id = a.animal_id
            JOIN shelters s ON s.id = a.shelter_id
            {where}
            ORDER BY a.submitted_at DESC
        """

        return paginate(
            self.connection,
            count_sql=count_sql,
            items_sql=items_sql,
            params=params,
            page=page,
            limit=limit,
        )