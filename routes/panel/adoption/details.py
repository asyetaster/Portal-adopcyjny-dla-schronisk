from flask import Flask, abort

from auth import shelter_required
from operations.adoption.GetAdoptionApplicationQuery import GetAdoptionApplicationQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/applications/<int:application_id>")
    @shelter_required()
    @page("panel/applications/details.html")
    def panel_adoption_application_details(
        shelter_id: int,
        application_id: int,
        get_application: GetAdoptionApplicationQuery,
    ):
        application = get_application.execute(
            application_id=application_id, shelter_id=shelter_id
        )
        if application is None:
            abort(404)
        return {"application": application}