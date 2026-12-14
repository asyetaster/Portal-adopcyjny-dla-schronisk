from flask import Flask, flash, g, redirect, url_for

from auth import shelter_required
from operations.volunteering.UpdateShelterVolunteeringOfferCommand import (
    UpdateShelterVolunteeringOfferCommand,
)
from routes.volunteering import read_offer_form
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering")
    @shelter_required(write=True)
    @page("panel/volunteering/offer.html", write=True)
    def panel_volunteering_offer_update(shelter_id: int, update: UpdateShelterVolunteeringOfferCommand):
        update.execute(actor_id=g.user["id"], shelter_id=shelter_id, **read_offer_form())
        flash("Oferta wolontariatu zapisana.")
        return redirect(url_for("panel_volunteering_offer", shelter_id=shelter_id), code=303)
