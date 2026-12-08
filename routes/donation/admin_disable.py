from flask import Flask, flash, g, redirect, request, url_for

from auth import admin_required
from operations.donation.DisableShelterDonationsCommand import DisableShelterDonationsCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/admin/shelters/<int:shelter_id>/donations/disable")
    @admin_required
    @page("admin/donations/activations.html", write=True)
    def admin_donation_disable(shelter_id: int, disable: DisableShelterDonationsCommand):
        disable.execute(
            actor_id=g.user["id"], shelter_id=shelter_id, reason=request.form.get("reason", "")
        )
        flash("Wpłaty placówki zostały wyłączone.")
        return redirect(url_for("admin_donation_activations"), code=303)
