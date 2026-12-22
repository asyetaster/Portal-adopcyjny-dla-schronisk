from flask import Flask, abort, flash, g, redirect, url_for

from operations.adoption.EvaluateAnimalCompatibilityQuery import (
    EvaluateAnimalCompatibilityQuery,
)
from operations.animal.GetAnimalProfileQuery import GetAnimalProfileQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/animals/<int:animal_id>/apply")
    @page("public/animals/apply.html")
    def adoption_apply_form(
        animal_id: int,
        get_animal: GetAnimalProfileQuery,
        eval_compat: EvaluateAnimalCompatibilityQuery,
    ):
        # Sprawdź czy zwierzę jest dostępne do adopcji
        animal = get_animal.execute(animal_id, viewer_id=g.user["id"] if g.user else 0)
        if animal is None:
            abort(404)

        if animal["status"] != "Available":
            flash("To zwierzę nie jest dostępne do adopcji.")
            return redirect(url_for("animal_details", animal_id=animal_id))

        # Pobierz dopasowanie dla zalogowanego użytkownika
        compatibility = None
        has_profile = False
        if g.user:
            compat_result = eval_compat.execute(g.user["id"], animal_id)
            compatibility = compat_result["items"]
            has_profile = compat_result["has_profile"]

        return {
            "animal": animal,
            "compatibility": compatibility,
            "has_profile": has_profile,
        }