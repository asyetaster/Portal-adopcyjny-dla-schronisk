from flask import Flask

from auth import shelter_required
from operations.volunteering.GetShelterVolunteeringOfferQuery import GetShelterVolunteeringOfferQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/volunteering")
    @shelter_required()
    @page("panel/volunteering/offer.html")
    def panel_volunteering_offer(shelter_id: int, get_offer: GetShelterVolunteeringOfferQuery):
        return {"offer": get_offer.execute(shelter_id)}
