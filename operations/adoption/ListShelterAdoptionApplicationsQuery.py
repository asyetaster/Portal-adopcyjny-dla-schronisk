from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.pagination import paginate


class ListShelterAdoptionApplicationsQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        shelter_id: int,
        animal_id: int = 0,
        status: str = "",
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """Lista zgłoszeń adopcyjnych do danej placówki (panel placówki)."""
        params = {"shelter_id": shelter_id}
        where = "WHERE a.shelter_id = :shelter_id"
        if animal_id:
            where += " AND a.animal_id = :animal_id"
            params["animal_id"] = animal_id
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
                u.first_name AS applicant_first_name, u.last_name AS applicant_last_name,
                u.email AS applicant_email, u.phone AS applicant_phone
            FROM adoption_applications a
            JOIN animals an ON an.id = a.animal_id
            JOIN users u ON u.id = a.applicant_id
            {where}
            ORDER BY
                CASE a.status
                    WHEN 'Submitted' THEN 1
                    WHEN 'InContact' THEN 2
                    WHEN 'Withdrawn' THEN 3
                    WHEN 'ClosedWithoutAdoption' THEN 4
                    WHEN 'Adopted' THEN 5
                    ELSE 6
                END,
                a.submitted_at DESC
        """

        return paginate(
            self.connection,
            count_sql=count_sql,
            items_sql=items_sql,
            params=params,
            page=page,
            limit=limit,
        )