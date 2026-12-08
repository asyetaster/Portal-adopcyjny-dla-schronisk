from sqlalchemy import text
from sqlalchemy.engine import Connection

from operations.donation import check_availability, format_pln
from operations.errors import BusinessRuleError


class StartDonationCommand:
    """Nowa wpłata w statusie ``Pending``. Zwraca jej id.

    Warunki z D13 sprawdzane teraz, nie przez flagi; kwota w limitach placówki.
    Zapisuje kopię odbiorcy i wersji zasad z chwili wpłaty. Wpłata nie wpływa
    na adopcję ani zgłoszenia (AC-042).
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, *, user_id: int, shelter_id: int, amount: int, animal_id: int = 0) -> int:
        check = check_availability(self.connection, shelter_id, animal_id)
        if not check["available"]:
            raise BusinessRuleError(check["reason"])
        settings = check["settings"]

        if amount < settings["min_amount"]:
            raise BusinessRuleError(f"Najmniejsza kwota to {format_pln(settings['min_amount'])}.")
        if settings["max_amount"] and amount > settings["max_amount"]:
            raise BusinessRuleError(f"Największa kwota to {format_pln(settings['max_amount'])}.")
        if not settings["allow_custom_amount"] and amount not in settings["suggested_amounts"]:
            raise BusinessRuleError("Wybierz jedną z proponowanych kwot.")

        return self.connection.execute(
            text("""
                INSERT INTO donations (
                    user_id, shelter_id, animal_id, amount, recipient_name, terms_version
                ) VALUES (
                    :user_id, :shelter_id, :animal_id, :amount, :recipient_name, :terms_version
                )
                RETURNING id
            """),
            {
                "user_id": user_id,
                "shelter_id": shelter_id,
                "animal_id": animal_id or None,
                "amount": amount,
                "recipient_name": settings["recipient_name"],
                "terms_version": settings["terms_version"],
            },
        ).scalar_one()
