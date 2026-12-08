from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.animal import ensure_shelter_writable, get_shelter_animal
from operations.donation import ANIMAL_DONATION_STATUSES
from operations.errors import BusinessRuleError


class SetAnimalDonationAvailabilityCommand:
    """Panel: wyłączenie / ponowne włączenie wsparcia wskazanego zwierzęcia (BR-060).

    Domyślnie wsparcie jest włączone od publikacji karty
    (``PublishAnimalProfileCommand``); kierownik może je tu wyłączyć.
    Włączyć można tylko kartę opublikowaną (``Available`` / ``AdoptionInProgress``).
    Adopcja i wycofanie wyłączają wsparcie same (``end_animal_activity``).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, actor_id: int, shelter_id: int, animal_id: int, enabled: bool) -> None:
        ensure_shelter_writable(self.connection, shelter_id)
        animal = get_shelter_animal(self.connection, shelter_id, animal_id)
        if enabled and animal["status"] not in ANIMAL_DONATION_STATUSES:
            raise BusinessRuleError("Wsparcie można włączyć tylko dla opublikowanej karty.")

        self.connection.execute(
            text("""
                UPDATE animals SET
                    donations_enabled = :enabled,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :animal_id AND shelter_id = :shelter_id
            """),
            {"enabled": int(bool(enabled)), "animal_id": animal_id, "shelter_id": shelter_id},
        )
