"""Walidatory formularzy dla panelu placówki - zgłoszenia adopcyjne."""

from flask import abort, request


def read_review_form() -> dict:
    """Pola z formularza rozpoczęcia kontaktu."""
    message = request.form.get("message", "").strip()
    return {"message": message}


def read_close_form() -> dict:
    """Pola z formularza zamknięcia bez adopcji."""
    reason = request.form.get("reason", "").strip()
    if not reason:
        abort(400, description="Podaj powód zamknięcia zgłoszenia.")
    return {"reason": reason}