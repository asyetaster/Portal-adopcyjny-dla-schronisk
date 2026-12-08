from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.donation.SetShelterDonationStatisticsVisibilityCommand import (
    SetShelterDonationStatisticsVisibilityCommand,
)
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/donations/visibility")
    @shelter_required(manager=True, write=True)
    @page("panel/donations/settings.html", write=True)
    def panel_donation_visibility(
        shelter_id: int, set_visibility: SetShelterDonationStatisticsVisibilityCommand
    ):
        public = request.form.get("public") == "1"
        set_visibility.execute(actor_id=g.user["id"], shelter_id=shelter_id, public=public)
        flash("Statystyki wsparcia są teraz " + ("publiczne." if public else "ukryte."))
        return redirect(url_for("panel_donation_settings_edit", shelter_id=shelter_id), code=303)
