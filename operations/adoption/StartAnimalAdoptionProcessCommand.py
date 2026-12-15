from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import BusinessRuleError, NotFoundError
from operations.common import now_utc, record_event


class StartAnimalAdoptionProcessCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        actor_id: int,
        shelter_id: int,
        animal_id: int,
        application_id: int = 0,
    ) -> None:
        """Rozpoczyna proces adopcyjny dla zwierzęcia.

        application_id = 0 -> proces poza portalem (External).
        application_id > 0 -> proces przez portal (Portal).
        """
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
        if row["status"] != "Available":
            raise BusinessRuleError("Proces adopcyjny można rozpocząć tylko dla zwierzęcia dostępnego (Available).")

        # Jeśli podano application_id, sprawdź czy należy do tego zwierzęcia i placówki
        if application_id > 0:
            app = self.connection.execute(
                text("""
                    SELECT id, animal_id, shelter_id, status
                    FROM adoption_applications
                    WHERE id = :application_id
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
                raise BusinessRuleError("Nie można rozpocząć procesu z tego zgłoszenia.")

        # Zmień status zwierzęcia na AdoptionInProgress
        # adoption_type ustawiamy dopiero przy CompleteAnimalAdoptionCommand (CONSTRAINT)
        self.connection.execute(
            text("""
                UPDATE animals
                SET status = 'AdoptionInProgress',
                    adoption_application_id = :application_id,
                    updated_at = :updated_at
                WHERE id = :animal_id
            """),
            {
                "animal_id": animal_id,
                "application_id": application_id if application_id > 0 else None,
                "updated_at": now_utc(),
            },
        )

        # Zamknij pozostałe otwarte zgłoszenia do tego zwierzęcia - także przy
        # procesie poza portalem. Wybrane zgłoszenie (gdy proces idzie przez
        # portal) zostaje otwarte w statusie InContact.
        other_apps = self.connection.execute(
            text("""
                SELECT id, status FROM adoption_applications
                WHERE animal_id = :animal_id
                AND id != :application_id
                AND status IN ('Submitted', 'InContact')
            """),
            {"animal_id": animal_id, "application_id": application_id},
        ).mappings().all()

        for app in other_apps:
            app_id = app["id"]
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
                (
                    "Rozpoczęto proces adopcyjny z innym kandydatem"
                    if application_id > 0
                    else "Rozpoczęto proces adopcyjny poza portalem"
                ),
                None,  # system
            )

        # Zdarzenie dla wybranego zgłoszenia. Status zgłoszenia pozostaje
        # InContact - „W trakcie adopcji” jest statusem zwierzęcia, którego
        # nie wolno zapisywać jako statusu zgłoszenia (check w bazie). Dlatego
        # wpis w historii mówi o tym wprost: jako zmiana statusu przy przejściu
        # Submitted -> InContact, inaczej jako wiadomość pracownika.
        if application_id > 0:
            current_app_status = self.connection.execute(
                text("SELECT status FROM adoption_applications WHERE id = :id"),
                {"id": application_id},
            ).scalar_one()

            if current_app_status == "Submitted":
                self.connection.execute(
                    text("""
                        UPDATE adoption_applications
                        SET status = 'InContact',
                            updated_at = :updated_at
                        WHERE id = :id
                    """),
                    {"id": application_id, "updated_at": now_utc()},
                )
                record_event(
                    self.connection,
                    "adoption_application_events",
                    application_id,
                    "StatusChange",
                    "Submitted",
                    "InContact",
                    "Rozpoczęto proces adopcyjny — zwierzę jest teraz oznaczone jako „W trakcie adopcji”.",
                    actor_id,
                )
            else:
                record_event(
                    self.connection,
                    "adoption_application_events",
                    application_id,
                    "Message",
                    None,
                    None,
                    "Rozpoczęto proces adopcyjny — zwierzę jest teraz oznaczone jako „W trakcie adopcji”.",
                    actor_id,
                )

        # Placeholder na maile - queue_mail()