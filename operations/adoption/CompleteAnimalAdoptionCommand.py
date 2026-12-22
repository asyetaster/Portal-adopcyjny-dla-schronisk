import json
from datetime import datetime
from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event, end_animal_activity, queue_adoption_closed_animal_adopted_mail, queue_adoption_status_mail


class CompleteAnimalAdoptionCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        animal_id: int,
        adopted_at: str,
        application_id: int = 0,
        notes: str = "",
    ) -> None:
        """Zakończa adopcję zwierzęcia.

        application_id = 0 -> adopcja poza portalem (External).
        application_id > 0 -> adopcja przez portal (Portal).
        """
        # Walidacja daty
        try:
            adopted_dt = datetime.fromisoformat(adopted_at.replace("Z", "+00:00"))
        except ValueError:
            raise BusinessRuleError("Nieprawidłowy format daty adopted_at. Użyj ISO-8601 UTC.")
        if adopted_dt > datetime.now(adopted_dt.tzinfo or adopted_dt.tzinfo):
            raise BusinessRuleError("Data adopcji nie może być w przyszłości.")

        # Pobierz zwierzę i sprawdź uprawnienia
        row = self.connection.execute(
            text("""
                SELECT id, name, shelter_id, status, adoption_type, adoption_application_id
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
            raise BusinessRuleError("Można zakończyć adopcję tylko dla zwierzęcia w procesie (AdoptionInProgress).")

        # Jeśli Podano application_id, sprawdź czy pasuje
        if application_id > 0:
            app = self.connection.execute(
                text("""
                    SELECT
                        a.id AS application_id, a.animal_id, a.shelter_id, a.status,
                        a.contact_name, a.contact_email,
                        u.first_name AS applicant_first_name,
                        an.name AS animal_name, s.name AS shelter_name,
                        s.contact_email AS shelter_email
                    FROM adoption_applications a
                    JOIN animals an ON an.id = a.animal_id
                    JOIN shelters s ON s.id = a.shelter_id
                    LEFT JOIN users u ON u.id = a.applicant_id
                    WHERE a.id = :application_id
                """),
                {"application_id": application_id},
            ).mappings().first()

            if app is None:
                raise NotFoundError()
            if app["animal_id"] != animal_id:
                raise BusinessRuleError("Zgłoszenie nie dotyczy tego zwierzęcia.")
            if app["shelter_id"] != shelter_id:
                raise BusinessRuleError("Zgłoszenie nie należy do tej placówki.")
            if app["status"] not in ("Submitted", "InContact"):
                raise BusinessRuleError("Nie można zakończyć adopcji przez zamknięte zgłoszenie.")

            adoption_type = "Portal"
        else:
            adoption_type = "External"

        # Zmień status zwierzęcia na Adopted
        self.connection.execute(
            text("""
                UPDATE animals
                SET status = 'Adopted',
                    adoption_type = :adoption_type,
                    adoption_application_id = :application_id,
                    adopted_at = :adopted_at,
                    adoption_notes = :notes,
                    donations_enabled = 0,
                    updated_at = :updated_at
                WHERE id = :animal_id
            """),
            {
                "animal_id": animal_id,
                "adoption_type": adoption_type,
                "application_id": application_id if application_id > 0 else None,
                "adopted_at": adopted_at,
                "notes": notes,
                "updated_at": now_utc(),
            },
        )

        # Jeśli adopcja przez portal - ustaw wybrane zgłoszenie na Adopted
        if application_id > 0:
            # Pobierz obecny status aplikacji
            current_app_status = self.connection.execute(
                text("SELECT status FROM adoption_applications WHERE id = :id"),
                {"id": application_id},
            ).scalar_one()

            self.connection.execute(
                text("""
                    UPDATE adoption_applications
                    SET status = 'Adopted',
                        closed_at = :closed_at,
                        updated_at = :updated_at
                    WHERE id = :application_id
                """),
                {"application_id": application_id, "closed_at": now_utc(), "updated_at": now_utc()},
            )
            record_event(
                self.connection,
                "adoption_application_events",
                application_id,
                "StatusChange",
                current_app_status,
                "Adopted",
                notes,
                actor_id,
            )
            queue_adoption_status_mail(app, status="Adopted")

            # Zamknij pozostałe otwarte zgłoszenia do tego zwierzęcia
            other_apps = self.connection.execute(
                text("""
                    SELECT
                        a.id AS application_id, a.status, a.shelter_id,
                        a.contact_name, a.contact_email,
                        u.first_name AS applicant_first_name,
                        an.name AS animal_name, s.name AS shelter_name,
                        s.contact_email AS shelter_email
                    FROM adoption_applications a
                    JOIN animals an ON an.id = a.animal_id
                    JOIN shelters s ON s.id = a.shelter_id
                    LEFT JOIN users u ON u.id = a.applicant_id
                    WHERE a.animal_id = :animal_id
                    AND a.id != :application_id
                    AND a.status IN ('Submitted', 'InContact')
                """),
                {"animal_id": animal_id, "application_id": application_id},
            ).mappings().all()

            for app in other_apps:
                app_id = app["application_id"]
                self.connection.execute(
                    text("""
                        UPDATE adoption_applications
                        SET status = 'ClosedWithoutAdoption',
                            closed_at = :closed_at,
                            updated_at = :updated_at
                        WHERE id = :app_id
                    """),
                    {"app_id": app_id, "closed_at": now_utc(), "updated_at": now_utc()},
                )
                record_event(
                    self.connection,
                    "adoption_application_events",
                    app_id,
                    "StatusChange",
                    app["status"],
                    "ClosedWithoutAdoption",
                    "Zwierzę adottowane przez innego kandydata",
                    None,  # system
                )
                queue_adoption_closed_animal_adopted_mail(app)

        # Wywołaj end_animal_activity (zamknie donations, itp.)
        # end_animal_activity zamknie też zgłoszenia (dla External), ale my juz to zrobilismy
        # dla Portal. Dla External wywolaj end_animal_activity bez argumentu application_id
        if application_id == 0:
            end_animal_activity(
                self.connection,
                animal_id,
                notes or "Adopcja poza portalem",
                adopted=True,
            )


