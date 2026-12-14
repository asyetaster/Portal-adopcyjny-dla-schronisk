from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.volunteering.SubmitVolunteerApplicationCommand import SubmitVolunteerApplicationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/shelters/<int:shelter_id>/volunteering/apply")
    @login_required
    @page("volunteering/apply.html", write=True)
    def volunteering_apply(shelter_id: int, submit: SubmitVolunteerApplicationCommand):
        form = request.form
        application_id = submit.execute(
            user_id=g.user["id"],
            shelter_id=shelter_id,
            availability=form.get("availability", ""),
            contact_name=form.get("contact_name", ""),
            contact_email=form.get("contact_email", ""),
            contact_phone=form.get("contact_phone", ""),
            preferred_forms=",".join(f for f in form.getlist("preferred_forms") if "," not in f),
            experience=form.get("experience", ""),
            message=form.get("message", ""),
            rules_accepted=form.get("rules_accepted") == "1",
            age_confirmed=form.get("age_confirmed") == "1",
        )
        flash("Zgłoszenie wolontariackie wysłane. Status: złożone.")
        return redirect(url_for("account_volunteering_details", application_id=application_id), code=303)
