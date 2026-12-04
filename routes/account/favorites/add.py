from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.adoption.AddAnimalToFavoritesCommand import AddAnimalToFavoritesCommand
from routes.account.favorites import read_favorite_form
from web import page


def register(app: Flask) -> None:
    @app.post("/animals/<int:animal_id>/favorite")
    @login_required
    @page("animals/details.html", write=True)
    def favorites_add(animal_id: int, add_favorite: AddAnimalToFavoritesCommand):
        read_favorite_form()
        add_favorite.execute(user_id=g.user["id"], animal_id=animal_id)
        flash("Dodano do ulubionych.")
        return redirect(request.referrer or url_for("animal_details", animal_id=animal_id), code=303)