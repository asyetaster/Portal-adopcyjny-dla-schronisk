from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.volunteering import forms_from_json


class GetShelterVolunteeringOfferQuery:
    """Oferta wolontariatu placówki + stan naboru; ``None``, gdy oferta nie istnieje.

    Zwraca też status i dane placówki. Widok publiczny pokazuje ofertę tylko
    dla ``shelter_status == 'Approved'``, panel pokazuje ją zawsze.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, shelter_id: int) -> dict | None:
        row = self.connection.execute(
            text("""
                SELECT
                    o.shelter_id, o.description, o.forms_of_help, o.requirements,
                    o.age_rules, o.onboarding_info, o.contact_info,
                    o.recruitment_open, o.recruitment_changed_at, o.updated_at,
                    s.name AS shelter_name, s.status AS shelter_status,
                    s.contact_email AS shelter_email
                FROM volunteering_offers o
                JOIN shelters s ON s.id = o.shelter_id
                WHERE o.shelter_id = :id
            """),
            {"id": shelter_id},
        ).mappings().first()
        if row is None:
            return None
        offer = dict(row)
        offer["forms"] = forms_from_json(offer.pop("forms_of_help"))
        offer["requirement_lines"] = [
            line.strip() for line in offer["requirements"].splitlines() if line.strip()
        ]
        return offer
