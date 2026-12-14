"""Trasy wolontariatu (M6): oferta publiczna, zgłoszenie, „Mój wolontariat”,
oferta i zgłoszenia w panelu placówki.
"""

from flask import request

from operations.volunteering import STATUSES


def read_status_filter() -> str:
    status = request.args.get("status", "")
    return status if status in STATUSES else ""


def read_offer_form() -> dict:
    """Pola oferty z formularza panelu (wymagalność i długości sprawdza operacja)."""
    return {
        "description": request.form.get("description", ""),
        "forms_of_help": request.form.get("forms_of_help", ""),
        "requirements": request.form.get("requirements", ""),
        "age_rules": request.form.get("age_rules", ""),
        "onboarding_info": request.form.get("onboarding_info", ""),
        "contact_info": request.form.get("contact_info", ""),
    }
