from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.donation.SetAnimalDonationAvailabilityCommand import (
    SetAnimalDonationAvailabilityCommand,
)
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/animals/<int:animal_id>/donations")
    @shelter_required(manager=True, write=True)
    @page("panel/animals/details.html", write=True)
    def panel_animal_donation_toggle(
        shelter_id: int, animal_id: int, set_availability: SetAnimalDonationAvailabilityCommand
    ):
        enabled = request.form.get("enabled") == "1"
        set_availability.execute(
            actor_id=g.user["id"], shelter_id=shelter_id, animal_id=animal_id, enabled=enabled
        )
        flash("Wsparcie zwierzęcia " + ("włączone." if enabled else "wyłączone."))
        return redirect(
            url_for("panel_animal_details", shelter_id=shelter_id, animal_id=animal_id), code=303
        )
