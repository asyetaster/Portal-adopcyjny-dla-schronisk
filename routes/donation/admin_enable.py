from flask import Flask, flash, g, redirect, url_for

from auth import admin_required
from operations.donation.EnableShelterDonationsCommand import EnableShelterDonationsCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/admin/shelters/<int:shelter_id>/donations/enable")
    @admin_required
    @page("admin/donations/activations.html", write=True)
    def admin_donation_enable(shelter_id: int, enable: EnableShelterDonationsCommand):
        enable.execute(actor_id=g.user["id"], shelter_id=shelter_id)
        flash("Wpłaty placówki zostały włączone.")
        return redirect(url_for("admin_donation_activations"), code=303)
