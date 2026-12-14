import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.volunteering import (
    MAX_TEXT_LENGTH,
    clean,
    ensure_shelter_writable,
    parse_forms,
)


class UpdateShelterVolunteeringOfferCommand:
    """Zapisuje (upsert) ofertę wolontariatu placówki. Nie zmienia stanu naboru (BR-062).

    Ofertę można przygotować także przed zatwierdzeniem placówki (R3); nabór
    otwiera dopiero ``OpenVolunteerRecruitmentCommand``. ``forms_of_help``
    to lista rozdzielona przecinkami.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        *,
        actor_id: int,
        shelter_id: int,
        description: str,
        forms_of_help: str,
        requirements: str = "",
        age_rules: str = "",
        onboarding_info: str = "",
        contact_info: str = "",
    ) -> None:
        ensure_shelter_writable(self.connection, shelter_id)

        params = {
            "shelter_id": shelter_id,
            "actor_id": actor_id,
            "description": clean(description, "Opis oferty", required=True),
            "forms_of_help": json.dumps(parse_forms(forms_of_help), ensure_ascii=False),
            "requirements": clean(requirements, "Wymagania"),
            "age_rules": clean(age_rules, "Zasady dotyczące wieku", max_length=MAX_TEXT_LENGTH),
            "onboarding_info": clean(onboarding_info, "Wdrożenie i dalsze kroki"),
            "contact_info": clean(contact_info, "Dane kontaktowe"),
        }
        self.connection.execute(
            text("""
                INSERT INTO volunteering_offers
                    (shelter_id, description, forms_of_help, requirements, age_rules,
                     onboarding_info, contact_info, updated_by)
                VALUES
                    (:shelter_id, :description, :forms_of_help, :requirements, :age_rules,
                     :onboarding_info, :contact_info, :actor_id)
                ON CONFLICT (shelter_id) DO UPDATE SET
                    description = excluded.description,
                    forms_of_help = excluded.forms_of_help,
                    requirements = excluded.requirements,
                    age_rules = excluded.age_rules,
                    onboarding_info = excluded.onboarding_info,
                    contact_info = excluded.contact_info,
                    updated_by = excluded.updated_by,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            """),
            params,
        )
