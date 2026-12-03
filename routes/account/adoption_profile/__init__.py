"""Walidatory formularza profilu warunków adopcyjnych."""

from flask import abort, request

from operations.errors import BusinessRuleError

# Dozwolone wartości
TRI_STATE = ("1", "0", "")
EXPERIENCE = ("None", "Basic", "Experienced", "")
ACTIVITY = ("Low", "Medium", "High", "")


def read_adoption_profile_form() -> dict:
    """Pola z formularza profilu warunków adopcyjnych.

    Wszystkie pola opcjonalne (pusty string = brak odpowiedzi).
    Zwraca dict z kluczami zgodnymi z UpdateMyAdoptionConditionsCommand.execute().
    """
    def get_tri(field: str) -> str:
        v = request.form.get(field, "")
        if v not in TRI_STATE:
            abort(400, description=f"{field}: dozwolone '1', '0' lub puste")
        return v

    def get_select(field: str, allowed: tuple) -> str:
        v = request.form.get(field, "")
        if v not in allowed:
            abort(400, description=f"{field}: niedozwolona wartość")
        return v

    return {
        "has_children": get_tri("has_children"),
        "has_dogs": get_tri("has_dogs"),
        "has_cats": get_tri("has_cats"),
        "experience": get_select("experience", EXPERIENCE),
        "activity_level": get_select("activity_level", ACTIVITY),
        "special_care_ready": get_tri("special_care_ready"),
        "additional_info": request.form.get("additional_info", "").strip(),
    }