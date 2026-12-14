from flask import Flask

from auth import shelter_required
from operations.shelter.GetShelterForManagementQuery import GetShelterForManagementQuery
from operations.volunteering.GetShelterVolunteeringOfferQuery import GetShelterVolunteeringOfferQuery
from operations.volunteering.ListShelterVolunteerApplicationsQuery import (
    ListShelterVolunteerApplicationsQuery,
)
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>")
    @shelter_required()
    @page("panel/dashboard.html")
    def panel_dashboard(
        shelter_id: int,
        get_shelter: GetShelterForManagementQuery,
        get_offer: GetShelterVolunteeringOfferQuery,
        list_applications: ListShelterVolunteerApplicationsQuery,
    ):
        offer = get_offer.execute(shelter_id)
        return {
            "shelter": get_shelter.execute(shelter_id),
            "volunteering_new": list_applications.execute(shelter_id, limit=1)["new_count"],
            "volunteering_open": bool(offer and offer["recruitment_open"]),
        }
