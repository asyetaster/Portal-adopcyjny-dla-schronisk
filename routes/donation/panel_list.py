from flask import Flask, request

from auth import shelter_required
from operations.animal.ListShelterAnimalsQuery import ListShelterAnimalsQuery
from operations.donation.GetDonationSettingsQuery import GetDonationSettingsQuery
from operations.donation.GetShelterDonationStatisticsQuery import (
    GetShelterDonationStatisticsQuery,
)
from operations.donation.ListShelterDonationsQuery import ListShelterDonationsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/donations")
    @shelter_required()
    @page("panel/donations/list.html")
    def panel_donation_list(
        shelter_id: int,
        list_donations: ListShelterDonationsQuery,
        get_stats: GetShelterDonationStatisticsQuery,
        get_settings: GetDonationSettingsQuery,
        list_animals: ListShelterAnimalsQuery,
    ):
        filters = {
            "status": request.args.get("status", ""),
            "animal_id": request.args.get("animal_id", 0, type=int),
            "date_from": request.args.get("date_from", ""),
            "date_to": request.args.get("date_to", ""),
        }
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_donations.execute(shelter_id, page=page_num, **filters)
        stats = get_stats.execute(
            shelter_id, date_from=filters["date_from"], date_to=filters["date_to"],
            public_only=False,
        )
        return {
            "donations": result["items"],
            "pagination": result["pagination"],
            "filters": filters,
            "stats": stats,
            "settings": get_settings.execute(shelter_id),
            "animals": list_animals.execute(shelter_id=shelter_id, limit=200)["items"],
        }
