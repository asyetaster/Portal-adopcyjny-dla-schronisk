from flask import Flask, abort, g

from auth import login_required
from operations.donation.GetDonationStatusQuery import GetDonationStatusQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/donations/<int:donation_id>")
    @login_required
    @page("account/donations/details.html")
    def account_donation_details(donation_id: int, get_status: GetDonationStatusQuery):
        donation = get_status.execute(g.user["id"], donation_id)
        if donation is None:
            abort(404)
        return {"donation": donation}
