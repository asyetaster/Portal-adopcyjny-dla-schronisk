import json
import re

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from mailer import queue_mail
from operations.errors import BusinessRuleError, NotFoundError
from operations.volunteering import (
    ACTIVE_STATUSES,
    MAX_EMAIL_LENGTH,
    MAX_FIELD_LENGTH,
    add_event,
    clean,
    forms_from_json,
    parse_forms,
)

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class SubmitVolunteerApplicationCommand:
    """Zgłoszenie chęci wolontariatu (BR-063): nie wymaga profilu adopcyjnego (AC-029).

    - placówka ``Approved`` z otwartym naborem (AC-030),
    - najwyżej jedno aktywne zgłoszenie osoby do placówki (BR-065, AC-032),
    - oba oświadczenia obowiązkowe; zamiast daty urodzenia tylko potwierdzenie wieku (BR-050),
    - ``preferred_forms``: lista rozdzielona przecinkami, tylko formy z oferty,
    - zdarzenie ``Submitted`` + mail do placówki (BR-066).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        *,
        user_id: int,
        shelter_id: int,
        availability: str,
        contact_name: str,
        contact_email: str,
        rules_accepted: bool,
        age_confirmed: bool,
        preferred_forms: str = "",
        experience: str = "",
        message: str = "",
        contact_phone: str = "",
    ) -> int:
        shelter = self.connection.execute(
            text("""
                SELECT s.name, s.status, s.contact_email, o.forms_of_help, o.recruitment_open
                FROM shelters s
                LEFT JOIN volunteering_offers o ON o.shelter_id = s.id
                WHERE s.id = :id
            """),
            {"id": shelter_id},
        ).mappings().first()
        if shelter is None:
            raise NotFoundError()
        if shelter["status"] != "Approved" or shelter["recruitment_open"] is None:
            raise BusinessRuleError("Ta placówka nie przyjmuje zgłoszeń wolontariackich.")
        if not shelter["recruitment_open"]:
            raise BusinessRuleError("Nabór wolontariuszy jest teraz zamknięty.")

        if not rules_accepted:
            raise BusinessRuleError("Potwierdź zapoznanie się z zasadami placówki.")
        if not age_confirmed:
            raise BusinessRuleError("Potwierdź, że spełniasz wymagania wieku.")

        name = clean(contact_name, "Imię i nazwisko", required=True, max_length=MAX_FIELD_LENGTH)
        email = clean(contact_email, "E-mail do kontaktu", required=True, max_length=MAX_EMAIL_LENGTH)
        if not EMAIL_PATTERN.fullmatch(email):
            raise BusinessRuleError("Podaj poprawny adres e-mail do kontaktu.")
        phone = clean(contact_phone, "Telefon", max_length=30)
        availability = clean(availability, "Orientacyjna dostępność", required=True)
        experience = clean(experience, "Doświadczenie")
        message = clean(message, "Wiadomość")

        forms = parse_forms(preferred_forms)
        allowed = forms_from_json(shelter["forms_of_help"])
        unknown = [f for f in forms if allowed and f not in allowed]
        if unknown:
            raise BusinessRuleError("Wybierz formy pomocy z oferty placówki.")

        active = self.connection.execute(
            text(f"""
                SELECT 1 FROM volunteer_applications
                WHERE applicant_id = :user_id AND shelter_id = :shelter_id
                  AND status IN ({", ".join(f"'{s}'" for s in ACTIVE_STATUSES)})
            """),
            {"user_id": user_id, "shelter_id": shelter_id},
        ).first()
        if active:
            raise BusinessRuleError("Masz już aktywne zgłoszenie wolontariackie do tej placówki.")

        try:
            application_id = self.connection.execute(
                text("""
                    INSERT INTO volunteer_applications
                        (shelter_id, applicant_id, preferred_forms, availability, experience,
                         message, contact_name, contact_email, contact_phone,
                         rules_accepted, age_confirmed)
                    VALUES
                        (:shelter_id, :user_id, :forms, :availability, :experience,
                         :message, :name, :email, :phone, 1, 1)
                    RETURNING id
                """),
                {
                    "shelter_id": shelter_id,
                    "user_id": user_id,
                    "forms": json.dumps(forms, ensure_ascii=False),
                    "availability": availability,
                    "experience": experience or None,
                    "message": message or None,
                    "name": name,
                    "email": email,
                    "phone": phone or None,
                },
            ).scalar_one()
        except IntegrityError:  # wyścig dwóch zgłoszeń: pilnuje go indeks unikalny
            raise BusinessRuleError("Masz już aktywne zgłoszenie wolontariackie do tej placówki.")

        add_event(
            self.connection, application_id,
            type="StatusChange", author_id=user_id, to_status="Submitted",
            message="Zgłoszenie wysłane.",
        )
        queue_mail(
            shelter["contact_email"],
            f"Nowe zgłoszenie wolontariackie: {name}",
            "volunteer_submitted.txt",
            shelter_name=shelter["name"],
            applicant_name=name,
            applicant_email=email,
            forms=forms,
            availability=availability,
        )
        return application_id
