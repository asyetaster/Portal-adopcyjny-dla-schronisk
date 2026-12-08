from flask import Flask, abort

from auth import admin_required
from operations.donation.GetDonationForAdminQuery import GetDonationForAdminQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/admin/donations/<int:donation_id>")
    @admin_required
    @page("admin/donations/details.html")
    def admin_donation_details(donation_id: int, get_donation: GetDonationForAdminQuery):
        donation = get_donation.execute(donation_id)
        if donation is None:
            abort(404)
        return {"donation": donation}
