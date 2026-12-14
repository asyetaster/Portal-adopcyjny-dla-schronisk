from flask import Flask, g, request

from auth import login_required
from operations.volunteering.ListMyVolunteerApplicationsQuery import ListMyVolunteerApplicationsQuery
from routes.volunteering import read_status_filter
from web import page


def register(app: Flask) -> None:
    @app.get("/account/volunteering")
    @login_required
    @page("account/volunteering/list.html")
    def account_volunteering_list(list_mine: ListMyVolunteerApplicationsQuery):
        status = read_status_filter()
        page_num = max(request.args.get("page", 1, type=int), 1)
        result = list_mine.execute(g.user["id"], status=status, page=page_num)
        return {"applications": result["items"], "pagination": result["pagination"], "status": status}
