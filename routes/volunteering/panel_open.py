from flask import Flask, flash, g, redirect, url_for

from auth import shelter_required
from operations.volunteering.OpenVolunteerRecruitmentCommand import OpenVolunteerRecruitmentCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/volunteering/open")
    @shelter_required(write=True)
    @page("panel/volunteering/offer.html", write=True)
    def panel_volunteering_open(shelter_id: int, open_recruitment: OpenVolunteerRecruitmentCommand):
        open_recruitment.execute(actor_id=g.user["id"], shelter_id=shelter_id)
        flash("Nabór otwarty. Oferta jest widoczna na profilu placówki.")
        return redirect(url_for("panel_volunteering_offer", shelter_id=shelter_id), code=303)
