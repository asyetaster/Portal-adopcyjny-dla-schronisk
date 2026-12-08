from sqlalchemy.engine import Connection

from operations.donation import DONATION_STATUSES
from operations.pagination import paginate


class ListDonationsForAdminQuery:
    """Admin: wpłaty ze wszystkich placówek, filtr po statusie i placówce."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, status: str = "", shelter_id: int = 0, page: int = 1, limit: int = 20) -> dict:
        conditions = []
        params: dict = {}
        if status in DONATION_STATUSES:
            conditions.append("d.status = :status")
            params["status"] = status
        if shelter_id:
            conditions.append("d.shelter_id = :shelter_id")
            params["shelter_id"] = shelter_id
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        return paginate(
            self.connection,
            count_sql=f"SELECT COUNT(*) FROM donations d {where}",
            items_sql=f"""
                SELECT
                    d.id, d.shelter_id, d.animal_id, d.amount, d.status, d.refunded_amount,
                    d.provider_payment_id, d.created_at, d.confirmed_at,
                    s.name AS shelter_name, a.name AS animal_name
                FROM donations d
                JOIN shelters s ON s.id = d.shelter_id
                LEFT JOIN animals a ON a.id = d.animal_id
                {where}
                ORDER BY d.created_at DESC, d.id DESC
            """,
            params=params,
            page=page,
            limit=limit,
        )
