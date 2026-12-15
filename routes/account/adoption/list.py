from flask import Flask, g, request

from auth import login_required
from operations.adoption.ListMyAdoptionApplicationsQuery import (
    ListMyAdoptionApplicationsQuery,
)
from web import page


def register(app: Flask) -> None:
    @app.get("/account/applications")
    @login_required
    @page("account/applications/list.html")
    def adoption_applications_list(
        list_my_applications: ListMyAdoptionApplicationsQuery,
    ):
        page_num = max(1, request.args.get("page", 1, type=int))
        status = request.args.get("status", "")
        result = list_my_applications.execute(
            user_id=g.user["id"], status=status, page=page_num
        )
        return {
            "applications": result["items"],
            "pagination": result["pagination"],
            "current_status": status,
        }