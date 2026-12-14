from flask import Flask, abort, g

from auth import login_required
from operations.volunteering import ACCEPTANCE_NOTE
from operations.volunteering.GetVolunteerApplicationQuery import GetVolunteerApplicationQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/volunteering/<int:application_id>")
    @login_required
    @page("account/volunteering/details.html")
    def account_volunteering_details(application_id: int, get_application: GetVolunteerApplicationQuery):
        # Tylko właściciel zgłoszenia (BR-066); cudze ID daje 404.
        application = get_application.execute(application_id, user_id=g.user["id"])
        if application is None:
            abort(404)
        return {"application": application, "acceptance_note": ACCEPTANCE_NOTE}
