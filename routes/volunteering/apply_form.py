from flask import Flask, abort, g

from auth import login_required
from operations.user.GetMyProfileQuery import GetMyProfileQuery
from operations.volunteering.GetShelterVolunteeringOfferQuery import GetShelterVolunteeringOfferQuery
from operations.volunteering.ListMyVolunteerApplicationsQuery import ListMyVolunteerApplicationsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/shelters/<int:shelter_id>/volunteering/apply")
    @login_required
    @page("volunteering/apply.html")
    def volunteering_apply_form(
        shelter_id: int,
        get_offer: GetShelterVolunteeringOfferQuery,
        get_profile: GetMyProfileQuery,
        list_mine: ListMyVolunteerApplicationsQuery,
    ):
        offer = get_offer.execute(shelter_id)
        if offer is None or offer["shelter_status"] != "Approved":
            abort(404)

        mine = list_mine.execute(g.user["id"], limit=100)["items"]
        active = next(
            (a for a in mine
             if a["shelter_id"] == shelter_id and a["status"] in ("Submitted", "InContact", "Accepted")),
            None,
        )
        # BR-063: przed wysłaniem widać wymagania i dane, które trafią do placówki.
        return {"offer": offer, "profile": get_profile.execute(g.user["id"]), "active_application": active}
