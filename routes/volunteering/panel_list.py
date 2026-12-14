from flask import Flask, request

from auth import shelter_required
from labels import LABELS
from operations.volunteering.ListShelterVolunteerApplicationsQuery import (
    ListShelterVolunteerApplicationsQuery,
)
from routes.volunteering import read_status_filter
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/volunteering/applications")
    @shelter_required()
    @page("panel/volunteering/applications.html")
    def panel_volunteering_list(shelter_id: int, list_applications: ListShelterVolunteerApplicationsQuery):
        status = read_status_filter()
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_applications.execute(shelter_id, status=status, page=page_num)
        return {
            "applications": result["items"],
            "pagination": result["pagination"],
            "new_count": result["new_count"],
            "status": status,
            "status_labels": LABELS["volunteering"],
        }
