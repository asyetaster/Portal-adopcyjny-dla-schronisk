from flask import Flask, g, request

from auth import login_required
from operations.donation.ListMyDonationsQuery import ListMyDonationsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/donations")
    @login_required
    @page("account/donations/list.html")
    def account_donation_list(list_donations: ListMyDonationsQuery):
        status = request.args.get("status", "")
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_donations.execute(g.user["id"], status=status, page=page_num)
        return {"donations": result["items"], "pagination": result["pagination"], "status": status}
