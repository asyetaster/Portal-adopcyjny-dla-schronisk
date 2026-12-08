from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.donation.DisableShelterDonationsCommand import DisableShelterDonationsCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/donations/disable")
    @shelter_required(manager=True, write=True)
    @page("panel/donations/settings.html", write=True)
    def panel_donation_disable(shelter_id: int, disable: DisableShelterDonationsCommand):
        disable.execute(
            actor_id=g.user["id"], shelter_id=shelter_id, reason=request.form.get("reason", "")
        )
        flash("Wyłączono przyjmowanie wpłat. Ponowne włączenie wymaga administratora.")
        return redirect(url_for("panel_donation_settings_edit", shelter_id=shelter_id), code=303)
