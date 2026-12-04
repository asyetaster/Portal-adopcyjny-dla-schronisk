from flask import Flask, g, request

from auth import login_required
from operations.adoption.ListMyFavoriteAnimalsQuery import ListMyFavoriteAnimalsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/favorites")
    @login_required
    @page("account/favorites.html")
    def favorites_list(list_favorites: ListMyFavoriteAnimalsQuery):
        page_num = max(1, request.args.get("page", 1, type=int))
        result = list_favorites.execute(user_id=g.user["id"], page=page_num)
        return {"favorites": result["items"], "pagination": result["pagination"]}