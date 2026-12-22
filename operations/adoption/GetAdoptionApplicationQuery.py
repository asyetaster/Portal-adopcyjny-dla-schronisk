import json
from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.errors import NotFoundError


class GetAdoptionApplicationQuery:
    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        application_id: int,
        user_id: int = 0,
        shelter_id: int = 0,
    ) -> dict | None:
        """Pobiera szczegóły zgłoszenia adopcyjnego z historią zdarzeń.

        Dostęp ma: kandydat (applicant_id = user_id) LUB pracownik placówki (shelter_id zgłoszenia).
        """
        row = self.connection.execute(
            text("""
                SELECT
                    a.id, a.animal_id, a.shelter_id, a.applicant_id, a.status,
                    a.message, a.contact_name, a.contact_email, a.contact_phone,
                    a.profile_snapshot, a.requirements_snapshot, a.match_snapshot,
                    a.match_rules_version, a.submitted_at, a.closed_at, a.updated_at,
                    an.name AS animal_name, an.species, an.status AS animal_status,
                    s.name AS shelter_name,
                    u.first_name AS applicant_first_name, u.last_name AS applicant_last_name,
                    u.email AS applicant_email, u.phone AS applicant_phone
                FROM adoption_applications a
                JOIN animals an ON an.id = a.animal_id
                JOIN shelters s ON s.id = a.shelter_id
                JOIN users u ON u.id = a.applicant_id
                WHERE a.id = :application_id
            """),
            {"application_id": application_id},
        ).mappings().first()

        if row is None:
            return None

        # Sprawdź uprawnienia
        if user_id and row["applicant_id"] != user_id:
            if not shelter_id or row["shelter_id"] != shelter_id:
                return None
        elif shelter_id and row["shelter_id"] != shelter_id:
            return None

        # Zdarzenia (historia)
        events = self.connection.execute(
            text("""
                SELECT
                    e.id, e.type, e.from_status, e.to_status, e.message,
                    e.author_id, e.created_at,
                    u.first_name AS author_first_name, u.last_name AS author_last_name,
                    u.email AS author_email
                FROM adoption_application_events e
                LEFT JOIN users u ON u.id = e.author_id
                WHERE e.application_id = :application_id
                ORDER BY e.created_at ASC
            """),
            {"application_id": application_id},
        ).mappings().all()

        result = dict(row)
        # Parsuj snapshoty JSON
        for key in ("profile_snapshot", "requirements_snapshot", "match_snapshot"):
            val = result.get(key)
            if val:
                try:
                    result[key] = json.loads(val)
                except json.JSONDecodeError:
                    result[key] = {}
            else:
                result[key] = {}

        result["events"] = [dict(e) for e in events]
        return result