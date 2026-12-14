from flask import Flask, abort

from auth import shelter_required
from operations.volunteering import ACCEPTANCE_NOTE
from operations.volunteering.GetVolunteerApplicationQuery import GetVolunteerApplicationQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/volunteering/applications/<int:application_id>")
    @shelter_required()
    @page("panel/volunteering/application.html")
    def panel_volunteering_details(
        shelter_id: int, application_id: int, get_application: GetVolunteerApplicationQuery
    ):
        # shelter_id zawęża zapytanie: zgłoszenie innej placówki daje 404 (BR-049, AC-005).
        application = get_application.execute(application_id, shelter_id=shelter_id)
        if application is None:
            abort(404)
        return {"application": application, "acceptance_note": ACCEPTANCE_NOTE}
