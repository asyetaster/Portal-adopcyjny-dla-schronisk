from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.volunteering.RejectVolunteerApplicationCommand import RejectVolunteerApplicationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/applications/<int:application_id>/reject")
    @shelter_required(write=True)
    @page("panel/volunteering/application.html", write=True)
    def panel_volunteering_reject(shelter_id: int, application_id: int, reject: RejectVolunteerApplicationCommand):
        reject.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            application_id=application_id,
            reason=request.form.get("reason", ""),
        )
        flash("Zgłoszenie odrzucone. Wolontariusz dostał wiadomość z powodem.")
        return redirect(
            url_for("panel_volunteering_details", shelter_id=shelter_id, application_id=application_id),
            code=303,
        )
