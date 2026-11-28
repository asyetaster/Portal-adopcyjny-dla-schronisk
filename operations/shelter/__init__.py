"""Moduł placówek (M2): stałe i wspólna walidacja pól profilu."""

from operations.errors import BusinessRuleError

VOIVODESHIPS = (
    "dolnośląskie",
    "kujawsko-pomorskie",
    "lubelskie",
    "lubuskie",
    "łódzkie",
    "małopolskie",
    "mazowieckie",
    "opolskie",
    "podkarpackie",
    "podlaskie",
    "pomorskie",
    "śląskie",
    "świętokrzyskie",
    "warmińsko-mazurskie",
    "wielkopolskie",
    "zachodniopomorskie",
)

MAX_SHELTER_NAME_LENGTH = 200
MAX_FIELD_LENGTH = 200
MAX_TEXT_LENGTH = 5000

REQUIRED_FIELDS = {
    "name": "Nazwa",
    "street_address": "Adres",
    "postal_code": "Kod pocztowy",
    "city": "Miejscowość",
    "voivodeship": "Województwo",
    "contact_email": "E-mail kontaktowy",
}


def shelter_params(
    *,
    name: str,
    street_address: str,
    postal_code: str,
    city: str,
    voivodeship: str,
    contact_email: str,
    description: str = "",
    adoption_rules: str = "",
    contact_phone: str = "",
    website: str = "",
) -> dict:
    """Czyści i sprawdza pola profilu placówki; zwraca parametry do SQL.

    Puste ``contact_phone`` / ``website`` zapisujemy jako NULL.
    """
    values = {
        "name": name.strip(),
        "street_address": street_address.strip(),
        "postal_code": postal_code.strip(),
        "city": city.strip(),
        "voivodeship": voivodeship.strip(),
        "contact_email": contact_email.strip(),
    }
    for field, label in REQUIRED_FIELDS.items():
        if not values[field]:
            raise BusinessRuleError(f"{label}: pole nie może być puste.")
    if len(values["name"]) > MAX_SHELTER_NAME_LENGTH:
        raise BusinessRuleError(
            f"Nazwa: maksymalnie {MAX_SHELTER_NAME_LENGTH} znaków."
        )
    if values["voivodeship"] not in VOIVODESHIPS:
        raise BusinessRuleError("Wybierz województwo z listy.")

    return {
        **values,
        "description": description.strip(),
        "adoption_rules": adoption_rules.strip(),
        "contact_phone": contact_phone.strip() or None,
        "website": website.strip() or None,
    }


def get_employment(connection, shelter_id: int, user_id: int) -> dict | None:
    """Wiersz ``shelter_employees`` + status placówki albo None."""
    from sqlalchemy import text

    row = connection.execute(
        text("""
            SELECT e.is_manager, s.status
            FROM shelter_employees e
            JOIN shelters s ON s.id = e.shelter_id
            WHERE e.shelter_id = :shelter_id AND e.user_id = :user_id
        """),
        {"shelter_id": shelter_id, "user_id": user_id},
    ).mappings().first()
    return dict(row) if row is not None else None


def get_shelter_status(connection, shelter_id: int) -> str:
    """Status placówki; ``NotFoundError``, gdy nie istnieje."""
    from sqlalchemy import text

    from operations.errors import NotFoundError

    status = connection.execute(
        text("SELECT status FROM shelters WHERE id = :id"),
        {"id": shelter_id},
    ).scalar_one_or_none()
    if status is None:
        raise NotFoundError()
    return status


# Zaproszenia do personelu dla osób bez konta (AssignShelterEmployeeCommand).
# Link z maila prowadzi do rejestracji z tokenem w parametrze ``invite``.
SHELTER_INVITATION_PATH = "/register?invite="
SHELTER_INVITATION_VALID_DAYS = 7

INVALID_INVITATION_MESSAGE = (
    "Zaproszenie jest nieprawidłowe, wygasło albo zostało już wykorzystane."
)

# Warunek „zaproszenie można przyjąć” (alias ``i`` = shelter_invitations,
# ``s`` = shelters). Placówka zablokowana nie przyjmuje nowych osób (R5).
OPEN_INVITATION_SQL = """
    i.accepted_at IS NULL
    AND i.revoked_at IS NULL
    AND i.expires_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
    AND s.status <> 'Blocked'
"""


def hash_invitation_token(token: str) -> str:
    """Skrót tokenu z linku zaproszenia - tylko on trafia do bazy."""
    import hashlib

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def find_open_invitation(connection, token: str) -> dict | None:
    """Ważne zaproszenie o danym tokenie (z nazwą placówki) albo None."""
    from sqlalchemy import text

    if not token:
        return None
    row = connection.execute(
        text(f"""
            SELECT
                i.id,
                i.shelter_id,
                i.email,
                i.is_manager,
                i.expires_at,
                s.name AS shelter_name
            FROM shelter_invitations AS i
            JOIN shelters AS s ON s.id = i.shelter_id
            WHERE i.token_hash = :token_hash
              AND {OPEN_INVITATION_SQL}
            LIMIT 1
        """),
        {"token_hash": hash_invitation_token(token)},
    ).mappings().first()
    return dict(row) if row is not None else None


def accept_open_invitations(connection, *, user_id: int, email: str) -> list[str]:
    """Przypisuje konto do placówek ze wszystkich ważnych zaproszeń na ``email``.

    Wołane tylko po rejestracji z linku z zaproszenia - token dowodzi, że
    rejestrujący ma dostęp do skrzynki, więc można przyjąć też zaproszenia
    z innych placówek na ten sam adres. Zwraca nazwy placówek.
    """
    from sqlalchemy import text

    invitations = connection.execute(
        text(f"""
            SELECT i.id, i.shelter_id, i.is_manager, i.invited_by, s.name AS shelter_name
            FROM shelter_invitations AS i
            JOIN shelters AS s ON s.id = i.shelter_id
            WHERE i.email = :email
              AND {OPEN_INVITATION_SQL}
            ORDER BY i.id
        """),
        {"email": email},
    ).mappings().all()

    for invitation in invitations:
        connection.execute(
            text("""
                INSERT OR IGNORE INTO shelter_employees
                    (shelter_id, user_id, is_manager, assigned_by)
                VALUES (:shelter_id, :user_id, :is_manager, :invited_by)
            """),
            {
                "shelter_id": invitation["shelter_id"],
                "user_id": user_id,
                "is_manager": invitation["is_manager"],
                "invited_by": invitation["invited_by"],
            },
        )
        connection.execute(
            text("""
                UPDATE shelter_invitations
                SET accepted_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                    accepted_by = :user_id
                WHERE id = :id
            """),
            {"id": invitation["id"], "user_id": user_id},
        )
    return [invitation["shelter_name"] for invitation in invitations]
