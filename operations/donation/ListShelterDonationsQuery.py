from sqlalchemy.engine import Connection

from operations.donation import DONATION_STATUSES
from operations.pagination import paginate


def date_conditions(column: str, date_from: str, date_to: str, params: dict) -> list[str]:
    """Zakres dat ``YYYY-MM-DD`` (włącznie z ``date_to``) dla kolumny ISO-8601."""
    conditions = []
    if date_from.strip():
        conditions.append(f"{column} >= :date_from")
        params["date_from"] = date_from.strip()[:10]
    if date_to.strip():
        conditions.append(f"{column} < date(:date_to, '+1 day')")
        params["date_to"] = date_to.strip()[:10]
    return conditions


class ListShelterDonationsQuery:
    """Panel: wpłaty placówki z filtrami (BR-058).

    Bez danych darczyńcy i instrumentu płatniczego: data, kwota, status,
    cel, zwierzę, identyfikator wpłaty, kwota zwrotu.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        shelter_id: int,
        status: str = "",
        animal_id: int = 0,
        date_from: str = "",
        date_to: str = "",
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        params: dict = {"shelter_id": shelter_id}
        conditions = ["d.shelter_id = :shelter_id"]
        if status in DONATION_STATUSES:
            conditions.append("d.status = :status")
            params["status"] = status
        if animal_id:
            conditions.append("d.animal_id = :animal_id")
            params["animal_id"] = animal_id
        conditions += date_conditions("d.created_at", date_from, date_to, params)
        where = " AND ".join(conditions)
        return paginate(
            self.connection,
            count_sql=f"SELECT COUNT(*) FROM donations d WHERE {where}",
            items_sql=f"""
                SELECT
                    d.id, d.animal_id, d.amount, d.status, d.refunded_amount,
                    d.created_at, d.confirmed_at, a.name AS animal_name
                FROM donations d
                LEFT JOIN animals a ON a.id = d.animal_id
                WHERE {where}
                ORDER BY d.created_at DESC, d.id DESC
            """,
            params=params,
            page=page,
            limit=limit,
        )
