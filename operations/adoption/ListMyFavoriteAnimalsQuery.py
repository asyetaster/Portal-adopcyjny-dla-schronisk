from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.pagination import paginate
from operations.common import VISIBLE_ANIMAL_SQL, MAIN_PHOTO_PATH_SQL, MAIN_PHOTO_ALT_SQL


class ListMyFavoriteAnimalsQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        user_id: int,
        page: int = 1,
        limit: int = 20,
    ) -> dict:
        """Lista ulubionych zwierząt użytkownika z paginacją.

        Zwraca aktualny status; ukryta karta jako "niedostępna" bez szczegółów (BR-023).
        """

        where = "WHERE f.user_id = :user_id"
        params = {"user_id": user_id}

        # Główny SQL z dołączeniem zwierząt i placówek
        items_sql = f"""
            SELECT
                a.id,
                a.name,
                a.species,
                a.sex,
                a.breed,
                a.size,
                a.age_min_months,
                a.age_max_months,
                a.status,
                a.is_hidden,
                a.published_at,
                a.last_confirmed_at,
                {MAIN_PHOTO_PATH_SQL} AS photo_path,
                {MAIN_PHOTO_ALT_SQL} AS photo_alt,
                s.id AS shelter_id,
                s.name AS shelter_name,
                s.city,
                s.voivodeship
            FROM favorite_animals f
            JOIN animals a ON a.id = f.animal_id
            JOIN shelters s ON s.id = a.shelter_id
            {where}
            ORDER BY f.created_at DESC
        """

        count_sql = f"""
            SELECT COUNT(*)
            FROM favorite_animals f
            JOIN animals a ON a.id = f.animal_id
            JOIN shelters s ON s.id = a.shelter_id
            {where}
        """

        result = paginate(
            self.connection,
            count_sql=count_sql,
            items_sql=items_sql,
            params=params,
            page=page,
            limit=limit,
        )

        # Dodaj flagę dostępności i etykietę statusu dla szablonu
        for item in result["items"]:
            if item["is_hidden"] == 1 or item["status"] not in ("Available", "AdoptionInProgress"):
                item["available"] = False
                item["availability_label"] = "Niedostępne"
            else:
                item["available"] = True
                item["availability_label"] = item["status"]

        return result