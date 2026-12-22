"""Wspólny kod operacji. Rozbudowywany w kolejnych milestone'ach.

Teraz: ``now_utc()``, fragmenty SQL z warunkami widoczności kart zwierząt
i ``end_animal_activity()``. Później dojdzie m.in. ``record_event()`` (M5).
"""

from datetime import datetime, timezone

from sqlalchemy import text

from operations.errors import BusinessRuleError
from labels import label
from mailer import queue_mail

# Taki sam format jak domyślne wartości kolumn w schemacie bazy (migrations/).
ISO_UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"

# BR-045: po tylu dniach bez potwierdzenia karta dostaje ostrzeżenie.
CONFIRMATION_THRESHOLD_DAYS = 30

# Karta widoczna publicznie (BR-012, R6, D13). Używać w zapytaniach, które
# łączą ``animals a`` z ``shelters s``. Szkic, wycofana, adoptowana, ukryta
# przez administratora albo z niezatwierdzonej / zablokowanej placówki: nie.
VISIBLE_ANIMAL_SQL = """
    a.status IN ('Available', 'AdoptionInProgress')
    AND a.is_hidden = 0
    AND s.status = 'Approved'
"""

# Kolumna 0/1: karta bez potwierdzenia aktualności od ponad 30 dni (BR-045).
# Dla szkicu (last_confirmed_at IS NULL) zawsze 0.
NEEDS_CONFIRMATION_SQL = f"""
    CASE
        WHEN a.last_confirmed_at IS NOT NULL
         AND a.last_confirmed_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now',
                                             '-{CONFIRMATION_THRESHOLD_DAYS} days')
        THEN 1 ELSE 0
    END
"""

# Zdjęcie na listy i karty: główne, a gdyby go zabrakło, pierwsze z kolei.
MAIN_PHOTO_PATH_SQL = """
    (SELECT p.file_path FROM animal_photos p
      WHERE p.animal_id = a.id
      ORDER BY p.is_main DESC, p.position, p.id LIMIT 1)
"""
MAIN_PHOTO_ALT_SQL = MAIN_PHOTO_PATH_SQL.replace("p.file_path", "p.alt_text")


def now_utc() -> str:
    """Aktualny czas jako ISO-8601 UTC, np. ``2026-11-08T12:30:00Z``."""
    return datetime.now(timezone.utc).strftime(ISO_UTC_FORMAT)


def record_event(
    connection,
    table: str,
    application_id: int,
    type: str,
    from_status: str | None,
    to_status: str | None,
    message: str | None,
    author_id: int | None,
) -> None:
    """Wpis do *_application_events."""
    connection.execute(
        text(f"""
            INSERT INTO {table} (application_id, type, from_status, to_status, message, author_id)
            VALUES (:application_id, :type, :from_status, :to_status, :message, :author_id)
        """),
        {
            "application_id": application_id,
            "type": type,
            "from_status": from_status,
            "to_status": to_status,
            "message": message,
            "author_id": author_id,
        },
    )


def _adoption_mail_context(row, *, audience: str = "candidate", status: str | None = None, reason: str | None = None) -> dict:
    """Wspólny kontekst maili adopcyjnych.

    Celowo bez treści ankiety/profilu i bez wiadomości kandydata - szczegóły
    mają być dostępne dopiero po zalogowaniu (BR-043/AC-019).
    """
    data = dict(row)
    application_id = data.get("application_id") or data.get("id")
    shelter_id = data.get("shelter_id")
    if audience == "shelter":
        first_name = ""
        application_path = f"/panel/shelters/{shelter_id}/applications/{application_id}"
    else:
        contact_name = (data.get("contact_name") or "").strip()
        first_name = contact_name.split()[0] if contact_name else (data.get("applicant_first_name") or "")
        application_path = f"/account/applications/{application_id}"

    ctx = {
        "first_name": first_name,
        "animal_name": data.get("animal_name") or "",
        "shelter_name": data.get("shelter_name") or "",
        "shelter_id": shelter_id,
        "application_id": application_id,
        "application_path": application_path,
    }
    if status is not None:
        ctx["status"] = status
        ctx["status_label"] = label(status, "adoption")
    if reason:
        ctx["reason"] = reason
    return ctx


def queue_adoption_mail(to: str | None, subject: str, template: str, row, *, audience: str = "candidate", status: str | None = None, reason: str | None = None) -> None:
    """Kolejkuje mail adopcyjny, jeśli adresat jest znany."""
    if not to:
        return
    subject = subject.replace("\r", " ").replace("\n", " ")
    queue_mail(
        to,
        subject,
        template,
        **_adoption_mail_context(row, audience=audience, status=status, reason=reason),
    )


def queue_adoption_status_mail(row, *, audience: str = "candidate", status: str, reason: str | None = None) -> None:
    """Mail o zmianie statusu zgłoszenia (kandydat albo placówka)."""
    data = dict(row)
    to = data.get("shelter_email") if audience == "shelter" else data.get("contact_email")
    subject = (
        f"Zgłoszenie adopcyjne ({label(status, 'adoption')}): {data.get('animal_name') or ''}"
        if audience == "shelter"
        else f"Zmiana statusu zgłoszenia adopcyjnego – {label(status, 'adoption')}: {data.get('animal_name') or ''}"
    )
    queue_adoption_mail(
        to,
        subject,
        "adoption_status_changed.txt",
        data,
        audience=audience,
        status=status,
        reason=reason,
    )


def queue_adoption_message_mail(row) -> None:
    """Mail o nowej wiadomości w zgłoszeniu - bez treści wiadomości."""
    data = dict(row)
    queue_adoption_mail(
        data.get("contact_email"),
        f"Nowa wiadomość ws. zgłoszenia adopcyjnego: {data.get('animal_name') or ''}",
        "adoption_message.txt",
        data,
    )


def queue_adoption_closed_animal_adopted_mail(row) -> None:
    """Mail do pozostałych kandydatów po adopcji zwierzęcia."""
    data = dict(row)
    queue_adoption_mail(
        data.get("contact_email"),
        f"Zakończenie ogłoszenia adopcyjnego: {data.get('animal_name') or ''}",
        "adoption_closed_animal_adopted.txt",
        data,
    )


def reopen_animal_after_application_closed(connection, application_id: int) -> bool:
    """Przywraca zwierzę do adopcji, gdy zamknięto zgłoszenie z nim powiązane.

    Dotyczy wyłącznie procesu przez portal: ``animals.adoption_application_id``
    wskazuje zamknięte właśnie zgłoszenie, a zwierzę jest ``AdoptionInProgress``.
    Zwraca ``True``, gdy status zwierzęcia faktycznie wrócił do ``Available``.
    """
    result = connection.execute(
        text("""
            UPDATE animals
            SET status = 'Available',
                adoption_type = NULL,
                adoption_application_id = NULL,
                adopted_at = NULL,
                adoption_notes = NULL,
                updated_at = :updated_at
            WHERE adoption_application_id = :application_id
              AND status = 'AdoptionInProgress'
        """),
        {"application_id": application_id, "updated_at": now_utc()},
    )
    return result.rowcount > 0


def end_animal_activity(connection, animal_id: int, reason: str, *, adopted: bool = False) -> None:
    """R7: skutki zakończenia aktywności karty (wycofanie, adopcja).

    M3: wyłącza zbiórkę wpłat na zwierzę. Kolejne milestone'y dopisują tu:
    M5 zamykanie otwartych zgłoszeń adopcyjnych (+ zdarzenie i mail),
    M7 anulowanie przyszłych terminów spacerów.
    ``reason`` jest już teraz w sygnaturze, bo użyje go M5 w zdarzeniu.
    """
    connection.execute(
        text("UPDATE animals SET donations_enabled = 0 WHERE id = :id"),
        {"id": animal_id},
    )

    # M5: zamknij otwarte zgłoszenia adopcyjne dla tego zwierzęcia
    # Pobierz ID zgłoszeń w statusie Submitted lub InContact
    rows = connection.execute(
        text("""
            SELECT
                a.id AS application_id, a.status, a.shelter_id,
                a.contact_name, a.contact_email,
                u.first_name AS applicant_first_name,
                an.name AS animal_name, s.name AS shelter_name,
                s.contact_email AS shelter_email
            FROM adoption_applications a
            JOIN animals an ON an.id = a.animal_id
            JOIN shelters s ON s.id = a.shelter_id
            LEFT JOIN users u ON u.id = a.applicant_id
            WHERE a.animal_id = :animal_id
            AND a.status IN ('Submitted', 'InContact')
        """),
        {"animal_id": animal_id},
    ).mappings().all()

    for row in rows:
        app_id = row["application_id"]
        # Zmień status na ClosedWithoutAdoption
        connection.execute(
            text("""
                UPDATE adoption_applications
                SET status = 'ClosedWithoutAdoption',
                    closed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                WHERE id = :id
            """),
            {"id": app_id},
        )
        # Zdarzenie StatusChange
        record_event(
            connection,
            "adoption_application_events",
            app_id,
            "StatusChange",
            row["status"],
            "ClosedWithoutAdoption",
            f"Zwierzę adottowane/cofnięte: {reason}",
            None,  # system
        )
        # Mail do kandydata po zakończeniu aktywności karty. Przy adopcji
        # używamy dedykowanego szablonu „ogłoszenie zakończone”, przy wycofaniu
        # ogólnego powiadomienia o zmianie statusu.
        if adopted:
            queue_adoption_closed_animal_adopted_mail(row)
        else:
            queue_adoption_status_mail(row, status="ClosedWithoutAdoption")