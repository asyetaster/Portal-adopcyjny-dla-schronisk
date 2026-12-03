from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError


# Wersja kwestionariusza – inkrementuj przy zmianie pytań/reguł.
QUESTIONNAIRE_VERSION = 1

# Dozwolone wartości dla pól trójstanowych (tak/nie/brak odpowiedzi).
TRI_STATE_VALUES = ("1", "0", "")

# Dozwolone wartości dla selectów.
EXPERIENCE_VALUES = ("None", "Basic", "Experienced", "")
ACTIVITY_VALUES = ("Low", "Medium", "High", "")


class UpdateMyAdoptionConditionsCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        user_id: int,
        has_children: str = "",
        has_dogs: str = "",
        has_cats: str = "",
        experience: str = "",
        activity_level: str = "",
        special_care_ready: str = "",
        additional_info: str = "",
    ) -> None:
        """Upsert profilu warunków adopcyjnych.

        Puste stringi ("") = brak odpowiedzi (BR-024).
        Zapisuje `questionnaire_version` ze stałej.
        """
        # Walidacja trójstanowych
        for field_name, value in [
            ("has_children", has_children),
            ("has_dogs", has_dogs),
            ("has_cats", has_cats),
            ("special_care_ready", special_care_ready),
        ]:
            if value not in TRI_STATE_VALUES:
                raise BusinessRuleError(f"Pole {field_name}: dozwolone wartości to '1', '0' lub ''.")

        # Walidacja selectów
        if experience not in EXPERIENCE_VALUES:
            raise BusinessRuleError("Doświadczenie: dozwolone 'None', 'Basic', 'Experienced' lub ''.")
        if activity_level not in ACTIVITY_VALUES:
            raise BusinessRuleError("Aktywność: dozwolone 'Low', 'Medium', 'High' lub ''.")

        # Upsert: INSERT OR REPLACE (SQLite)
        self.connection.execute(
            text("""
                INSERT INTO adoption_profiles (
                    user_id, has_children, has_dogs, has_cats,
                    experience, activity_level, special_care_ready,
                    additional_info, questionnaire_version,
                    updated_at
                ) VALUES (
                    :user_id, :has_children, :has_dogs, :has_cats,
                    :experience, :activity_level, :special_care_ready,
                    :additional_info, :questionnaire_version,
                    strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                )
                ON CONFLICT(user_id) DO UPDATE SET
                    has_children = excluded.has_children,
                    has_dogs = excluded.has_dogs,
                    has_cats = excluded.has_cats,
                    experience = excluded.experience,
                    activity_level = excluded.activity_level,
                    special_care_ready = excluded.special_care_ready,
                    additional_info = excluded.additional_info,
                    questionnaire_version = excluded.questionnaire_version,
                    updated_at = excluded.updated_at
            """),
            {
                "user_id": user_id,
                "has_children": has_children or None,
                "has_dogs": has_dogs or None,
                "has_cats": has_cats or None,
                "experience": experience or None,
                "activity_level": activity_level or None,
                "special_care_ready": special_care_ready or None,
                "additional_info": additional_info or None,
                "questionnaire_version": QUESTIONNAIRE_VERSION,
            },
        )