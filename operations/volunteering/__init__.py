"""Moduł wolontariatu (M6): wspólne stałe i funkcje pomocnicze."""

import json

from sqlalchemy import text

from operations.errors import BusinessRuleError, NotFoundError
from operations.shelter import get_shelter_status

STATUSES = ("Submitted", "InContact", "Accepted", "Rejected", "Withdrawn", "Ended")
# BR-065: aktywne zgłoszenie to nowe, w kontakcie albo zaakceptowane.
ACTIVE_STATUSES = ("Submitted", "InContact", "Accepted")

MAX_TEXT_LENGTH = 5000
MAX_FIELD_LENGTH = 200
MAX_FORMS_OF_HELP = 20
MAX_EMAIL_LENGTH = 254

BLOCKED_MESSAGE = "Placówka jest zablokowana — panel działa tylko do odczytu."
ACCEPTANCE_NOTE = (
    "Akceptacja w portalu oznacza pozytywną obsługę zgłoszenia. Nie zastępuje formalności, "
    "wdrożenia ani szkolenia wymaganych przez schronisko."
)


def clean(value: str, label: str, *, required: bool = False, max_length: int = MAX_TEXT_LENGTH) -> str:
    """Obcina białe znaki, pilnuje wymagalności i długości pola tekstowego."""
    value = (value or "").strip()
    if required and not value:
        raise BusinessRuleError(f"{label}: pole nie może być puste.")
    if len(value) > max_length:
        raise BusinessRuleError(f"{label}: maksymalnie {max_length} znaków.")
    return value


def parse_forms(csv: str) -> list[str]:
    """``"spacery, karmienie"`` → ``["spacery", "karmienie"]`` (bez pustych i duplikatów)."""
    forms: list[str] = []
    for part in (csv or "").split(","):
        part = part.strip()
        if not part or part in forms:
            continue
        if len(part) > MAX_FIELD_LENGTH:
            raise BusinessRuleError(f"Forma pomocy: maksymalnie {MAX_FIELD_LENGTH} znaków.")
        forms.append(part)
    if len(forms) > MAX_FORMS_OF_HELP:
        raise BusinessRuleError(f"Można podać najwyżej {MAX_FORMS_OF_HELP} form pomocy.")
    return forms


def forms_from_json(raw: str | None) -> list[str]:
    try:
        value = json.loads(raw or "[]")
    except ValueError:
        return []
    return [str(v) for v in value] if isinstance(value, list) else []


def ensure_shelter_writable(connection, shelter_id: int) -> str:
    """Zablokowana placówka ma panel tylko do odczytu (R5). Zwraca status placówki."""
    status = get_shelter_status(connection, shelter_id)
    if status == "Blocked":
        raise BusinessRuleError(BLOCKED_MESSAGE)
    return status


def get_shelter_application(connection, shelter_id: int, application_id: int) -> dict:
    """Zgłoszenie z danej placówki albo ``NotFoundError``.

    ``WHERE id AND shelter_id`` sprawia, że podmiana ID w adresie nie da dostępu
    do zgłoszenia innej placówki (BR-049, AC-005).
    """
    row = connection.execute(
        text("""
            SELECT a.*, s.name AS shelter_name, s.contact_email AS shelter_email
            FROM volunteer_applications a
            JOIN shelters s ON s.id = a.shelter_id
            WHERE a.id = :id AND a.shelter_id = :shelter_id
        """),
        {"id": application_id, "shelter_id": shelter_id},
    ).mappings().first()
    if row is None:
        raise NotFoundError()
    return dict(row)


def add_event(
    connection,
    application_id: int,
    *,
    type: str,
    author_id: int | None,
    from_status: str | None = None,
    to_status: str | None = None,
    message: str | None = None,
) -> None:
    """Wpis w historii zgłoszenia (autor + data, BR-064)."""
    connection.execute(
        text("""
            INSERT INTO volunteer_application_events
                (application_id, type, from_status, to_status, message, author_id)
            VALUES (:application_id, :type, :from_status, :to_status, :message, :author_id)
        """),
        {
            "application_id": application_id,
            "type": type,
            "from_status": from_status,
            "to_status": to_status,
            "message": message or None,
            "author_id": author_id,
        },
    )


def change_status(
    connection,
    application: dict,
    *,
    to_status: str,
    author_id: int | None,
    message: str = "",
    instructions: str | None = None,
) -> None:
    """Zmienia status zgłoszenia i zapisuje zdarzenie.

    Zamknięcie (status nieaktywny) ustawia ``closed_at``, jak wymaga schemat.
    """
    closing = to_status not in ACTIVE_STATUSES
    connection.execute(
        text("""
            UPDATE volunteer_applications
            SET
                status = :to_status,
                instructions = COALESCE(:instructions, instructions),
                closed_at = CASE WHEN :closing = 1
                                 THEN strftime('%Y-%m-%dT%H:%M:%SZ', 'now') ELSE NULL END,
                updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            WHERE id = :id
        """),
        {
            "id": application["id"],
            "to_status": to_status,
            "instructions": instructions,
            "closing": int(closing),
        },
    )
    add_event(
        connection,
        application["id"],
        type="StatusChange",
        author_id=author_id,
        from_status=application["status"],
        to_status=to_status,
        message=message,
    )
