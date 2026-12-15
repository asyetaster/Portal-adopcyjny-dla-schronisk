"""Walidatory formularzy dla panelu placówki - zgłoszenia adopcyjne."""

from flask import abort, request


def read_review_form() -> dict:
    """Pola z formularza rozpoczęcia kontaktu."""
    message = request.form.get("message", "").strip()
    return {"message": message}


def read_message_form() -> dict:
    """Pola z formularza wiadomości do kandydata."""
    message = request.form.get("message", "").strip()
    if not message:
        abort(400, description="Wiadomość nie może być pusta.")
    return {"message": message}


def read_close_form() -> dict:
    """Pola z formularza zamknięcia bez adopcji."""
    reason = request.form.get("reason", "").strip()
    if not reason:
        abort(400, description="Podaj powód zamknięcia zgłoszenia.")
    return {"reason": reason}


def read_start_process_form() -> dict:
    """Pola z formularza rozpoczęcia procesu adopcyjnego.

    Brak application_id (albo 0) oznacza proces poza portalem.
    """
    return {"application_id": request.form.get("application_id", 0, type=int)}


def read_reopen_form() -> dict:
    """Pola z formularza przywrócenia zwierzęcia do adopcji."""
    reason = request.form.get("reason", "").strip()
    if not reason:
        abort(400, description="Podaj powód przywrócenia.")
    return {"reason": reason}


def read_complete_form() -> dict:
    """Pola z formularza zakończenia adopcji."""
    adopted_at = request.form.get("adopted_at", "").strip()
    application_id = request.form.get("application_id", 0, type=int)
    notes = request.form.get("notes", "").strip()
    return {
        "adopted_at": adopted_at,
        "application_id": application_id,
        "notes": notes,
    }