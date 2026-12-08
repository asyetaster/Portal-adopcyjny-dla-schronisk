from flask import Flask, request

from auth import admin_required
from operations.donation.ListDonationActivationRequestsQuery import (
    ListDonationActivationRequestsQuery,
)
from web import page


def register(app: Flask) -> None:
    @app.get("/admin/donations/activations")
    @admin_required
    @page("admin/donations/activations.html")
    def admin_donation_activations(list_requests: ListDonationActivationRequestsQuery):
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_requests.execute(page=page_num)
        return {"items": result["items"], "pagination": result["pagination"]}
