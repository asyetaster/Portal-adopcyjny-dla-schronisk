from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.volunteering.StartVolunteerApplicationReviewCommand import StartVolunteerApplicationReviewCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/applications/<int:application_id>/review")
    @shelter_required(write=True)
    @page("panel/volunteering/application.html", write=True)
    def panel_volunteering_review(shelter_id: int, application_id: int, start_review: StartVolunteerApplicationReviewCommand):
        start_review.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            application_id=application_id,
            message=request.form.get("message", ""),
        )
        flash("Zgłoszenie w kontakcie. Wolontariusz dostał wiadomość.")
        return redirect(
            url_for("panel_volunteering_details", shelter_id=shelter_id, application_id=application_id),
            code=303,
        )
