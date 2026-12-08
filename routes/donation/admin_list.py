from flask import Flask, request

from auth import admin_required
from operations.donation.ListDonationsForAdminQuery import ListDonationsForAdminQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/admin/donations")
    @admin_required
    @page("admin/donations/list.html")
    def admin_donation_list(list_donations: ListDonationsForAdminQuery):
        status = request.args.get("status", "")
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_donations.execute(status=status, page=page_num)
        return {"donations": result["items"], "pagination": result["pagination"], "status": status}
