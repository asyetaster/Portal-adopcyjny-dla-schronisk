from flask import Flask, request

from auth import shelter_required
from operations.adoption.ListShelterAdoptionApplicationsQuery import (
    ListShelterAdoptionApplicationsQuery,
)
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/applications")
    @shelter_required()
    @page("panel/applications/list.html")
    def panel_adoption_applications_list(
        shelter_id: int,
        list_shelter_applications: ListShelterAdoptionApplicationsQuery,
    ):
        page_num = max(1, request.args.get("page", 1, type=int))
        animal_id = request.args.get("animal_id", 0, type=int)
        status = request.args.get("status", "")
        result = list_shelter_applications.execute(
            shelter_id=shelter_id,
            animal_id=animal_id,
            status=status,
            page=page_num,
        )
        return {
            "applications": result["items"],
            "pagination": result["pagination"],
            "current_status": status,
            "current_animal_id": animal_id,
        }