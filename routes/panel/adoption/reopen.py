from flask import Flask, abort, flash, g, redirect, url_for

from auth import shelter_required
from operations.animal.GetAnimalProfileForManagementQuery import (
    GetAnimalProfileForManagementQuery,
)
from operations.adoption.ReopenAnimalForAdoptionCommand import (
    ReopenAnimalForAdoptionCommand,
)
from routes.panel.adoption import read_reopen_form
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/animals/<int:animal_id>/adoption/reopen")
    @shelter_required()
    @page("panel/animals/details.html", write=True)
    def panel_adoption_animal_reopen(
        shelter_id: int,
        animal_id: int,
        get_animal: GetAnimalProfileForManagementQuery,
        reopen: ReopenAnimalForAdoptionCommand,
    ):
        # Sprawdź czy zwierzę należy do placówki
        animal = get_animal.execute(shelter_id, animal_id)
        if animal is None:
            abort(404)

        data = read_reopen_form()
        try:
            reopen.execute(
                actor_id=g.user["id"],
                shelter_id=shelter_id,
                animal_id=animal_id,
                reason=data["reason"],
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e), "error")
                return {"animal": animal}
            raise

        flash("Zwierzę przywrócone do adopcji.", "success")
        return redirect(
            url_for("panel_animal_details", shelter_id=shelter_id, animal_id=animal_id),
            code=303,
        )