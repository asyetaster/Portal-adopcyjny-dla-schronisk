from flask import Flask, abort, g

from operations.animal.GetAnimalProfileQuery import GetAnimalProfileQuery
from operations.donation.GetAnimalDonationStatisticsQuery import (
    GetAnimalDonationStatisticsQuery,
)
from operations.donation.GetDonationOptionsQuery import GetDonationOptionsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/animals/<int:animal_id>")
    @page("animals/details.html")
    def animal_details(
        animal_id: int,
        get_animal: GetAnimalProfileQuery,
        get_donation_options: GetDonationOptionsQuery,
        get_donation_stats: GetAnimalDonationStatisticsQuery,
    ):
        animal = get_animal.execute(animal_id, viewer_id=g.user["id"] if g.user else 0)
        if animal is None:
            abort(404)  # szkic, wycofana, ukryta i adoptowana wyglądają jak nieistniejące
        # M8: „Nakarm psiaka” / „Wesprzyj” tylko, gdy wpłata jest teraz możliwa (D13).
        options = get_donation_options.execute(animal["shelter_id"], animal_id)
        return {
            "animal": animal,
            "donation_available": bool(options and options["available"]),
            "donation_stats": get_donation_stats.execute(animal_id),
        }