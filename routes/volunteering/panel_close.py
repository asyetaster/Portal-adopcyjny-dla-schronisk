from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.volunteering.CloseVolunteerRecruitmentCommand import CloseVolunteerRecruitmentCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/close")
    @shelter_required(write=True)
    @page("panel/volunteering/offer.html", write=True)
    def panel_volunteering_close(shelter_id: int, close_recruitment: CloseVolunteerRecruitmentCommand):
        close_recruitment.execute(
            actor_id=g.user["id"], shelter_id=shelter_id, reason=request.form.get("reason", "")
        )
        flash("Nabór zamknięty. Istniejące zgłoszenia zostają bez zmian.")
        return redirect(url_for("panel_volunteering_offer", shelter_id=shelter_id), code=303)
