import json
import sqlite3
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError as SQLAlchemyIntegrityError

from operations.errors import BusinessRuleError, NotFoundError
from operations.adoption.GetMyAdoptionConditionsQuery import GetMyAdoptionConditionsQuery
from operations.adoption.EvaluateAnimalCompatibilityQuery import EvaluateAnimalCompatibilityQuery
from operations.animal.GetAnimalProfileQuery import GetAnimalProfileQuery
from operations.common import now_utc, record_event, queue_adoption_mail
from operations.adoption.matching import RULES_VERSION


class SubmitAdoptionApplicationCommand:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        user_id: int,
        animal_id: int,
        contact_name: str,
        contact_email: str,
        contact_phone: str = "",
        message: str = "",
    ) -> int:
        """Wysyła zgłoszenie adopcyjne.

        Zwraca ID utworzonego zgłoszenia.
        """
        # Sprawdź zwierzę: musi być Available i widoczne
        animal_query = GetAnimalProfileQuery(self.connection)
        animal = animal_query.execute(animal_id, viewer_id=0)

        if animal is None:
            raise NotFoundError()
        if animal["status"] != "Available":
            raise BusinessRuleError("To zwierzę nie jest dostępne do adopcji.")

        # Sprawdź placówkę
        shelter = self.connection.execute(
            text("SELECT status FROM shelters WHERE id = :id"),
            {"id": animal["shelter_id"]},
        ).scalar_one_or_none()
        if shelter != "Approved":
            raise BusinessRuleError("Placówka nie jest zatwierdzona.")

        # Pobierz profil adopcyjny kandydata
        profile_query = GetMyAdoptionConditionsQuery(self.connection)
        profile = profile_query.execute(user_id)

        # Pobierz wymagania zwierzęcia
        requirements = animal.get("requirements")

        # Oblicz dopasowanie
        match_query = EvaluateAnimalCompatibilityQuery(self.connection)
        match_result = match_query.execute(user_id, animal_id)
        match_items = match_result["items"]

        # Snapshoty jako JSON
        profile_snapshot = json.dumps(profile, ensure_ascii=False) if profile else "{}"
        requirements_snapshot = json.dumps(requirements, ensure_ascii=False) if requirements else "{}"
        match_snapshot = json.dumps(match_items, ensure_ascii=False)

        # Wstaw zgłoszenie (unikalny indeks zablokuje drugie aktywne)
        try:
            result = self.connection.execute(
                text("""
                    INSERT INTO adoption_applications (
                        animal_id, shelter_id, applicant_id, status, message,
                        contact_name, contact_email, contact_phone,
                        profile_snapshot, requirements_snapshot, match_snapshot,
                        match_rules_version, submitted_at, updated_at
                    ) VALUES (
                        :animal_id, :shelter_id, :applicant_id, 'Submitted', :message,
                        :contact_name, :contact_email, :contact_phone,
                        :profile_snapshot, :requirements_snapshot, :match_snapshot,
                        :match_rules_version, :submitted_at, :updated_at
                    )
                """),
                {
                    "animal_id": animal_id,
                    "shelter_id": animal["shelter_id"],
                    "applicant_id": user_id,
                    "message": message,
                    "contact_name": contact_name,
                    "contact_email": contact_email,
                    "contact_phone": contact_phone,
                    "profile_snapshot": profile_snapshot,
                    "requirements_snapshot": requirements_snapshot,
                    "match_snapshot": match_snapshot,
                    "match_rules_version": RULES_VERSION,
                    "submitted_at": now_utc(),
                    "updated_at": now_utc(),
                },
            )
        except SQLAlchemyIntegrityError as e:
            if isinstance(e.orig, sqlite3.IntegrityError):
                if "UNIQUE constraint failed: adoption_applications.applicant_id, adoption_applications.animal_id" in str(e.orig):
                    raise BusinessRuleError("Masz już otwarte zgłoszenie do tego zwierzęcia.")
            raise

        application_id = result.lastrowid

        # Zdarzenie StatusChange
        record_event(
            self.connection,
            "adoption_application_events",
            application_id,
            "StatusChange",
            None,
            "Submitted",
            message,
            user_id,
        )

        # Maile do kandydata i placówki - bez ankiety/profilu i bez treści
        # wiadomości kandydata (BR-043); szczegóły są w panelu po zalogowaniu.
        mail_row = {
            "application_id": application_id,
            "shelter_id": animal["shelter_id"],
            "contact_name": contact_name,
            "contact_email": contact_email,
            "applicant_first_name": "",
            "animal_name": animal["name"],
            "shelter_name": animal["shelter_name"],
            "shelter_email": animal["contact_email"],
        }
        queue_adoption_mail(
            contact_email,
            f"Zgłoszenie adopcyjne zwierzęcia „{animal['name']}” zostało wysłane",
            "adoption_submitted_candidate.txt",
            mail_row,
            status="Submitted",
        )
        queue_adoption_mail(
            animal["contact_email"],
            f"Nowe zgłoszenie adopcyjne: {animal['name']} – {animal['shelter_name']}",
            "adoption_submitted_shelter.txt",
            mail_row,
            audience="shelter",
            status="Submitted",
        )

        return application_id