from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.adoption.UpdateMyAdoptionConditionsCommand import UpdateMyAdoptionConditionsCommand
from routes.account.adoption_profile import read_adoption_profile_form
from web import page


def register(app: Flask) -> None:
    @app.post("/account/adoption-profile")
    @login_required
    @page("account/adoption_profile.html", write=True)
    def adoption_profile_update(update_profile: UpdateMyAdoptionConditionsCommand):
        data = read_adoption_profile_form()
        update_profile.execute(user_id=g.user["id"], **data)
        flash("Profil warunków adopcyjnych zaktualizowany.")
        return redirect(url_for("adoption_profile_edit"), code=303)