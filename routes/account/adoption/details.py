from flask import Flask, abort, g

from auth import login_required
from operations.adoption.GetAdoptionApplicationQuery import GetAdoptionApplicationQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/applications/<int:application_id>")
    @login_required
    @page("account/applications/details.html")
    def adoption_application_details(
        application_id: int,
        get_application: GetAdoptionApplicationQuery,
    ):
        application = get_application.execute(
            application_id=application_id, user_id=g.user["id"]
        )
        if application is None:
            abort(404)
        return {"application": application}