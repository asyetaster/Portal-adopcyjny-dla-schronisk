from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation import load_settings


class GetDonationSettingsQuery:
    """Panel i admin: ustawienia wpłat placówki; ``None``, gdy jeszcze ich nie ma."""

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, shelter_id: int) -> dict | None:
        settings = load_settings(self.connection, shelter_id)
        if settings is None:
            return None
        shelter = self.connection.execute(
            text("SELECT name, status FROM shelters WHERE id = :id"), {"id": shelter_id}
        ).mappings().first()
        settings["shelter_name"] = shelter["name"] if shelter else None
        settings["shelter_status"] = shelter["status"] if shelter else None
        return settings
