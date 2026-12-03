from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.adoption.GetMyAdoptionConditionsQuery import GetMyAdoptionConditionsQuery
from operations.adoption.matching import evaluate, RULES_VERSION


class EvaluateAnimalCompatibilityQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, user_id: int, animal_id: int) -> dict:
        """Porównuje profil użytkownika z wymaganiami zwierzęcia.

        Zwraca wynik dopasowania + metadane.
        """
        # Pobierz profil użytkownika
        profile_query = GetMyAdoptionConditionsQuery(self.connection)
        profile = profile_query.execute(user_id)

        # Pobierz wymagania zwierzęcia (bez is_favorite, compatibility)
        from operations.animal.GetAnimalProfileQuery import GetAnimalProfileQuery
        animal_query = GetAnimalProfileQuery(self.connection)
        animal = animal_query.execute(animal_id, viewer_id=0)

        if animal is None:
            from operations.errors import NotFoundError
            raise NotFoundError()

        requirements = animal.get("requirements")

        items = evaluate(profile, requirements)

        # Policz kategorie
        counts = {
            "Match": sum(1 for i in items if i["category"] == "Match"),
            "Mismatch": sum(1 for i in items if i["category"] == "Mismatch"),
            "NoData": sum(1 for i in items if i["category"] == "NoData"),
            "NotApplicable": sum(1 for i in items if i["category"] == "NotApplicable"),
        }

        return {
            "rules_version": RULES_VERSION,
            "items": items,
            "counts": counts,
            "has_profile": profile is not None,
        }