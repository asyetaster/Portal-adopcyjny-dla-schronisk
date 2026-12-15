"""Wspólny kod operacji. Rozbudowywany w kolejnych milestone'ach.

Teraz: ``now_utc()``, fragmenty SQL z warunkami widoczności kart zwierząt
i ``end_animal_activity()``. Później dojdzie m.in. ``record_event()`` (M5).
"""

from datetime import datetime, timezone

from sqlalchemy import text

from operations.errors import BusinessRuleError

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


def end_animal_activity(connection, animal_id: int, reason: str) -> None:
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
            SELECT id FROM adoption_applications
            WHERE animal_id = :animal_id
            AND status IN ('Submitted', 'InContact')
        """),
        {"animal_id": animal_id},
    ).mappings().all()

    for row in rows:
        app_id = row["id"]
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
            None,
            "ClosedWithoutAdoption",
            f"Zwierzę adottowane/cofnięte: {reason}",
            None,  # system
        )
        # Placeholder na mail - queue_mail()