import hashlib

MAX_NAME_LENGTH = 100
MAX_EMAIL_LENGTH = 254

MIN_PASSWORD_LENGTH = 8

# Zmiana e-maila: link potwierdzający wysyłany na nowy adres.
EMAIL_CHANGE_CONFIRM_PATH = "/account/email/confirm/"
EMAIL_CHANGE_VALID_HOURS = 24


def hash_email_change_token(token: str) -> str:
    """Skrót tokenu z linku - tylko on trafia do bazy."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
