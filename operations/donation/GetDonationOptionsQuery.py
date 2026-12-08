from sqlalchemy.engine import Connection

from operations.donation import check_availability


class GetDonationOptionsQuery:
    """Formularz wpłaty: odbiorca, cel, zasady, prowizje, kwoty i dostępność (AC-022, D13).

    ``None``, gdy placówka nie istnieje albo nie ma ustawień wpłat.
    Gdy wpłata jest niemożliwa, ``available`` jest fałszem, a ``reason``
    wyjaśnia dlaczego.
    """

    def __init__(self, connection: Connection):
        self.connection = connection

    def execute(self, shelter_id: int, animal_id: int = 0) -> dict | None:
        check = check_availability(self.connection, shelter_id, animal_id)
        settings = check["settings"]
        if check["shelter"] is None or settings is None:
            return None
        animal = check["animal"]
        return {
            "available": check["available"],
            "reason": check["reason"],
            "shelter_id": shelter_id,
            "shelter_name": check["shelter"]["name"],
            "animal_id": animal["id"] if animal else 0,
            "animal_name": animal["name"] if animal else None,
            "animal_species": animal["species"] if animal else None,
            "recipient_name": settings["recipient_name"],
            "terms_text": settings["terms_text"],
            "terms_version": settings["terms_version"],
            "fees_info": settings["fees_info"],
            "support_contact": settings["support_contact"],
            "suggested_amounts": settings["suggested_amounts"],
            "min_amount": settings["min_amount"],
            "max_amount": settings["max_amount"],
            "allow_custom_amount": bool(settings["allow_custom_amount"]),
        }
