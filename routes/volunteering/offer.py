from flask import Flask, abort, g

from operations.volunteering.GetShelterVolunteeringOfferQuery import GetShelterVolunteeringOfferQuery
from operations.volunteering.ListMyVolunteerApplicationsQuery import ListMyVolunteerApplicationsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/shelters/<int:shelter_id>/volunteering")
    @page("volunteering/offer.html")
    def volunteering_offer(
        shelter_id: int,
        get_offer: GetShelterVolunteeringOfferQuery,
        list_mine: ListMyVolunteerApplicationsQuery,
    ):
        offer = get_offer.execute(shelter_id)
        # Oferta jest publiczna tylko dla zatwierdzonej placówki (BR-014, R5).
        if offer is None or offer["shelter_status"] != "Approved":
            abort(404)

        active = None
        if g.user is not None:
            mine = list_mine.execute(g.user["id"], limit=100)["items"]
            active = next(
                (a for a in mine
                 if a["shelter_id"] == shelter_id and a["status"] in ("Submitted", "InContact", "Accepted")),
                None,
            )
        return {"offer": offer, "active_application": active}
