from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.adoption.RemoveAnimalFromFavoritesCommand import RemoveAnimalFromFavoritesCommand
from routes.account.favorites import read_favorite_form
from web import page


def register(app: Flask) -> None:
    @app.post("/animals/<int:animal_id>/unfavorite")
    @login_required
    @page("animals/details.html", write=True)
    def favorites_remove(animal_id: int, remove_favorite: RemoveAnimalFromFavoritesCommand):
        read_favorite_form()
        remove_favorite.execute(user_id=g.user["id"], animal_id=animal_id)
        flash("Usunięto z ulubionych.")
        return redirect(request.referrer or url_for("animal_details", animal_id=animal_id), code=303)