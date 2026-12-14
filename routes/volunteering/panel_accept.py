from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.volunteering.AcceptVolunteerApplicationCommand import AcceptVolunteerApplicationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/applications/<int:application_id>/accept")
    @shelter_required(write=True)
    @page("panel/volunteering/application.html", write=True)
    def panel_volunteering_accept(shelter_id: int, application_id: int, accept: AcceptVolunteerApplicationCommand):
        accept.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            application_id=application_id,
            instructions=request.form.get("instructions", ""),
        )
        flash("Zgłoszenie zaakceptowane. Wolontariusz dostał instrukcje.")
        return redirect(
            url_for("panel_volunteering_details", shelter_id=shelter_id, application_id=application_id),
            code=303,
        )
