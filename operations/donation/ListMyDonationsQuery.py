from sqlalchemy.engine import Connection

from operations.donation import DONATION_STATUSES
from operations.pagination import paginate


class ListMyDonationsQuery:
    """Historia wpłat użytkownika (BR-057): data, kwota, odbiorca, cel, status, zwrot."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, status: str = "", page: int = 1, limit: int = 20) -> dict:
        where = "d.user_id = :user_id"
        params: dict = {"user_id": user_id}
        if status in DONATION_STATUSES:
            where += " AND d.status = :status"
            params["status"] = status
        return paginate(
            self.connection,
            count_sql=f"SELECT COUNT(*) FROM donations d WHERE {where}",
            items_sql=f"""
                SELECT
                    d.id, d.shelter_id, d.animal_id, d.amount, d.status, d.refunded_amount,
                    d.recipient_name, d.created_at, d.confirmed_at,
                    s.name AS shelter_name, a.name AS animal_name
                FROM donations d
                JOIN shelters s ON s.id = d.shelter_id
                LEFT JOIN animals a ON a.id = d.animal_id
                WHERE {where}
                ORDER BY d.created_at DESC, d.id DESC
            """,
            params=params,
            page=page,
            limit=limit,
        )
