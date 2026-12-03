from sqlalchemy import text
from sqlalchemy.engine import Connection


class GetMyAdoptionConditionsQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int) -> dict | None:
        """Pobiera zapisane odpowiedzi profilu warunków adopcyjnych.

        Zwraca None, gdy profil nie istnieje.
        Puste pola w bazie (NULL) zwracane jako "" dla spójności z formularzem.
        Pola INTEGER (0/1) zamieniane na stringi "1"/"0" dla szablonu tristate.
        """
        row = self.connection.execute(
            text("""
                SELECT
                    user_id, has_children, has_dogs, has_cats,
                    experience, activity_level, special_care_ready,
                    additional_info, questionnaire_version, updated_at
                FROM adoption_profiles
                WHERE user_id = :user_id
            """),
            {"user_id": user_id},
        ).mappings().first()

        if row is None:
            return None

        # Zamień NULL na "" dla pól tekstowych, żeby szablon nie pokazał "None"
        # Zamień INTEGER 0/1 na stringi "0"/"1" dla tristate
        result = dict(row)
        for key in (
            "has_children", "has_dogs", "has_cats",
            "experience", "activity_level", "special_care_ready",
            "additional_info"
        ):
            if result[key] is None:
                result[key] = ""
            elif key in ("has_children", "has_dogs", "has_cats", "special_care_ready"):
                # INTEGER w bazie -> string dla szablonu
                result[key] = str(result[key])
        return result