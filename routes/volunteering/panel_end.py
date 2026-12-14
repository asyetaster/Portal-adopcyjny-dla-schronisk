from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.volunteering.EndVolunteerCooperationCommand import EndVolunteerCooperationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/applications/<int:application_id>/end")
    @shelter_required(write=True)
    @page("panel/volunteering/application.html", write=True)
    def panel_volunteering_end(shelter_id: int, application_id: int, end_cooperation: EndVolunteerCooperationCommand):
        end_cooperation.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            application_id=application_id,
            reason=request.form.get("reason", ""),
        )
        flash("Współpraca zakończona.")
        return redirect(
            url_for("panel_volunteering_details", shelter_id=shelter_id, application_id=application_id),
            code=303,
        )
