import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.animal import ensure_shelter_writable
from operations.donation import MAX_TEXT_LENGTH, format_pln, load_settings, required_text
from operations.errors import BusinessRuleError

MIN_AMOUNT_FLOOR = 100  # 1 zł
MAX_SUGGESTED = 6


class ConfigureShelterDonationSettingsCommand:
    """Kierownik: ustawienia wpłat placówki (upsert). Kwoty w groszach.

    ``suggested_amounts``: CSV, np. ``"1000,3000,5000"``. ``max_amount = 0``
    oznacza brak górnego limitu. Zmiana ``terms_text`` podbija ``terms_version``.
    Zapis nie włącza wpłat: robi to administrator (BR-055).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(
        self,
        *,
        actor_id: int,
        shelter_id: int,
        recipient_name: str,
        provider_recipient_id: str,
        suggested_amounts: str,
        min_amount: int,
        terms_text: str,
        support_contact: str,
        fees_info: str = "",
        max_amount: int = 0,
        allow_custom_amount: bool = True,
    ) -> None:
        ensure_shelter_writable(self.connection, shelter_id)

        recipient_name = required_text(recipient_name, "Odbiorca wpłat")
        provider_recipient_id = provider_recipient_id.strip()
        if len(provider_recipient_id) > 200:
            raise BusinessRuleError("Identyfikator u operatora: maksymalnie 200 znaków.")
        terms_text = required_text(terms_text, "Zasady wsparcia", max_length=MAX_TEXT_LENGTH)
        support_contact = required_text(support_contact, "Kontakt w sprawie wpłat")
        fees_info = fees_info.strip()
        if len(fees_info) > MAX_TEXT_LENGTH:
            raise BusinessRuleError(f"Informacja o prowizjach: maksymalnie {MAX_TEXT_LENGTH} znaków.")

        if min_amount < MIN_AMOUNT_FLOOR:
            raise BusinessRuleError(f"Kwota minimalna: co najmniej {format_pln(MIN_AMOUNT_FLOOR)}.")
        if max_amount < 0 or (max_amount and max_amount < min_amount):
            raise BusinessRuleError("Kwota maksymalna nie może być mniejsza od minimalnej.")
        max_value = max_amount or None

        amounts = self._parse_amounts(suggested_amounts)
        for amount in amounts:
            if amount < min_amount or (max_value and amount > max_value):
                raise BusinessRuleError(
                    f"Proponowana kwota {format_pln(amount)} jest poza limitami."
                )
        if not allow_custom_amount and not amounts:
            raise BusinessRuleError(
                "Bez własnej kwoty darczyńcy podaj co najmniej jedną proponowaną kwotę."
            )

        params = {
            "shelter_id": shelter_id,
            "recipient_name": recipient_name,
            "provider_recipient_id": provider_recipient_id,
            "suggested_amounts": json.dumps(amounts),
            "min_amount": min_amount,
            "max_amount": max_value,
            "allow_custom_amount": int(bool(allow_custom_amount)),
            "terms_text": terms_text,
            "support_contact": support_contact,
            "fees_info": fees_info,
            "actor_id": actor_id,
        }
        current = load_settings(self.connection, shelter_id)
        if current is None:
            self.connection.execute(
                text("""
                    INSERT INTO donation_settings (
                        shelter_id, recipient_name, provider_recipient_id, suggested_amounts,
                        min_amount, max_amount, allow_custom_amount, terms_text,
                        support_contact, fees_info, updated_by
                    ) VALUES (
                        :shelter_id, :recipient_name, :provider_recipient_id, :suggested_amounts,
                        :min_amount, :max_amount, :allow_custom_amount, :terms_text,
                        :support_contact, :fees_info, :actor_id
                    )
                """),
                params,
            )
            return

        params["terms_version"] = current["terms_version"] + (
            1 if current["terms_text"] != terms_text else 0
        )
        self.connection.execute(
            text("""
                UPDATE donation_settings SET
                    recipient_name = :recipient_name,
                    provider_recipient_id = :provider_recipient_id,
                    suggested_amounts = :suggested_amounts,
                    min_amount = :min_amount,
                    max_amount = :max_amount,
                    allow_custom_amount = :allow_custom_amount,
                    terms_text = :terms_text,
                    terms_version = :terms_version,
                    support_contact = :support_contact,
                    fees_info = :fees_info,
                    updated_by = :actor_id,
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE shelter_id = :shelter_id
            """),
            params,
        )

    @staticmethod
    def _parse_amounts(value: str) -> list[int]:
        amounts: list[int] = []
        for part in value.split(","):
            part = part.strip()
            if not part:
                continue
            try:
                amount = int(part)
            except ValueError:
                raise BusinessRuleError("Proponowane kwoty: podaj liczby oddzielone przecinkami.")
            if amount <= 0:
                raise BusinessRuleError("Proponowane kwoty muszą być dodatnie.")
            if amount not in amounts:
                amounts.append(amount)
        if len(amounts) > MAX_SUGGESTED:
            raise BusinessRuleError(f"Najwyżej {MAX_SUGGESTED} proponowanych kwot.")
        return sorted(amounts)
