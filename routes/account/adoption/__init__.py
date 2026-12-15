"""Walidatory formularzy dla zgłoszeń adopcyjnych."""

from flask import abort, request

from operations.errors import BusinessRuleError


def read_apply_form() -> dict:
    """Pola z formularza zgłoszenia adopcyjnego.

    Zwraca dict z kluczami zgodnymi z SubmitAdoptionApplicationCommand.execute().
    """
    contact_name = request.form.get("contact_name", "").strip()
    if not contact_name:
        abort(400, description="Imię i nazwisko są wymagane.")

    contact_email = request.form.get("contact_email", "").strip()
    if not contact_email or "@" not in contact_email:
        abort(400, description="Nieprawidłowy adres e-mail.")

    contact_phone = request.form.get("contact_phone", "").strip()

    message = request.form.get("message", "").strip()

    return {
        "contact_name": contact_name,
        "contact_email": contact_email,
        "contact_phone": contact_phone,
        "message": message,
    }