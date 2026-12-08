"""Moduł wsparcia finansowego (M8): wspólne stałe i zapytania pomocnicze."""

import json

from sqlalchemy import text

from operations.errors import BusinessRuleError

DONATION_STATUSES = (
    "Pending", "Succeeded", "Failed", "Cancelled", "PartiallyRefunded", "Refunded",
)
CONFIRMED_STATUSES = ("Succeeded", "PartiallyRefunded", "Refunded")
REFUND_STATUSES = ("PartiallyRefunded", "Refunded")
ANIMAL_DONATION_STATUSES = ("Available", "AdoptionInProgress")  # BR-060

MAX_TEXT_LENGTH = 5000
MAX_FIELD_LENGTH = 200


def format_pln(amount: int | None) -> str:
    """Grosze → ``12,50 zł`` (do komunikatów)."""
    amount = amount or 0
    return f"{amount // 100},{amount % 100:02d} zł"


def load_settings(connection, shelter_id: int) -> dict | None:
    row = connection.execute(
        text("SELECT * FROM donation_settings WHERE shelter_id = :id"), {"id": shelter_id}
    ).mappings().first()
    if row is None:
        return None
    settings = dict(row)
    settings["suggested_amounts"] = json.loads(settings["suggested_amounts"] or "[]")
    return settings


def check_availability(connection, shelter_id: int, animal_id: int = 0) -> dict:
    """Warunki rozpoczęcia wpłaty (D13, BR-055, BR-060) czytane w chwili użycia.

    Zwraca ``{"available", "reason", "settings", "shelter", "animal"}``.
    ``reason`` to komunikat dla użytkownika, gdy ``available`` jest fałszem.
    """
    shelter = connection.execute(
        text("SELECT id, name, status FROM shelters WHERE id = :id"), {"id": shelter_id}
    ).mappings().first()
    result = {
        "available": False, "reason": None, "settings": None,
        "shelter": dict(shelter) if shelter else None, "animal": None,
    }
    if shelter is None or shelter["status"] != "Approved":
        result["reason"] = "Ta placówka nie przyjmuje teraz wpłat."
        return result

    settings = load_settings(connection, shelter_id)
    result["settings"] = settings
    if settings is None or not settings["enabled"]:
        result["reason"] = "Ta placówka nie przyjmuje teraz wpłat."
        return result

    if animal_id:
        animal = connection.execute(
            text("""
                SELECT id, name, species, status, is_hidden, donations_enabled
                FROM animals WHERE id = :id AND shelter_id = :shelter_id
            """),
            {"id": animal_id, "shelter_id": shelter_id},
        ).mappings().first()
        result["animal"] = dict(animal) if animal else None
        if (
            animal is None
            or animal["status"] not in ANIMAL_DONATION_STATUSES
            or animal["is_hidden"]
            or not animal["donations_enabled"]
        ):
            result["reason"] = "Wsparcie tego zwierzęcia jest niedostępne."
            return result

    result["available"] = True
    return result


def required_text(value: str, label: str, *, max_length: int = MAX_FIELD_LENGTH) -> str:
    value = value.strip()
    if not value:
        raise BusinessRuleError(f"Pole „{label}” jest wymagane.")
    if len(value) > max_length:
        raise BusinessRuleError(f"{label}: maksymalnie {max_length} znaków.")
    return value
