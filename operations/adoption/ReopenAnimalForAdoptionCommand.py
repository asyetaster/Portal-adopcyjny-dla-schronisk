from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event


class ReopenAnimalForAdoptionCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        animal_id: int,
        reason: str,
    ) -> None:
        """Przywraca zwierzę do adopcji (Available)."""
        reason = reason.strip()
        if not reason:
            raise BusinessRuleError("Podaj powód przywrócenia do adopcji.")

        # Pobierz zwierzę i sprawdź uprawnienia
        row = self.connection.execute(
            text("""
                SELECT id, shelter_id, status, adoption_type, adoption_application_id
                FROM animals
                WHERE id = :animal_id
            """),
            {"animal_id": animal_id},
        ).mappings().first()

        if row is None:
            raise NotFoundError()
        if row["shelter_id"] != shelter_id:
            raise BusinessRuleError("Brak uprawnień do tego zwierzęcia.")
        if row["status"] != "AdoptionInProgress":
            raise BusinessRuleError("Można przywrócić tylko zwierzę w procesie adopcyjnym (AdoptionInProgress).")

        # Zmień status zwierzęcia na Available
        self.connection.execute(
            text("""
                UPDATE animals
                SET status = 'Available',
                    adoption_type = NULL,
                    adoption_application_id = NULL,
                    adopted_at = NULL,
                    adoption_notes = NULL,
                    updated_at = :updated_at
                WHERE id = :animal_id
            """),
            {"animal_id": animal_id, "updated_at": now_utc()},
        )

        # Jeśli było zgłoszenie, przywróć je do InContact
        if row["adoption_application_id"]:
            app_id = row["adoption_application_id"]
            # Pobierz obecny status aplikacji
            current_app_status = self.connection.execute(
                text("SELECT status FROM adoption_applications WHERE id = :id"),
                {"id": app_id},
            ).scalar_one()

            self.connection.execute(
                text("""
                    UPDATE adoption_applications
                    SET status = 'InContact',
                        closed_at = NULL,
                        updated_at = :updated_at
                    WHERE id = :app_id
                """),
                {"app_id": app_id, "updated_at": now_utc()},
            )
            # Status zgłoszenia zostaje InContact, więc samą zmianę statusu
            # zwierzęcia trzeba odnotować jako wiadomość (chyba że zgłoszenie
            # wraca do InContact z innego statusu - wtedy pilnujemy obu wpisów).
            message = f"Proces adopcyjny przerwany — zwierzę wróciło do statusu „Do adopcji”: {reason}"
            if current_app_status != "InContact":
                record_event(
                    self.connection,
                    "adoption_application_events",
                    app_id,
                    "StatusChange",
                    current_app_status,
                    "InContact",
                    message,
                    actor_id,
                )
            else:
                record_event(
                    self.connection,
                    "adoption_application_events",
                    app_id,
                    "Message",
                    None,
                    None,
                    message,
                    actor_id,
                )

        # Placeholder na maile - queue_mail() 