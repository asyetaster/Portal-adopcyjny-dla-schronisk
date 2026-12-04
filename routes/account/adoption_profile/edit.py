from flask import Flask, g

from operations.adoption.GetMyAdoptionConditionsQuery import GetMyAdoptionConditionsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/account/adoption-profile")
    @page("account/adoption_profile.html")
    def adoption_profile_edit(get_profile: GetMyAdoptionConditionsQuery):
        profile = get_profile.execute(g.user["id"])
        return {"profile": profile or {}}