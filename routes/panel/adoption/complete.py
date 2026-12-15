from flask import Flask, abort, flash, g, redirect, url_for

from auth import shelter_required
from operations.animal.GetAnimalProfileForManagementQuery import (
    GetAnimalProfileForManagementQuery,
)
from operations.adoption.CompleteAnimalAdoptionCommand import (
    CompleteAnimalAdoptionCommand,
)
from routes.panel.adoption import read_complete_form
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/animals/<int:animal_id>/adoption/complete")
    @shelter_required()
    @page("panel/animals/details.html", write=True)
    def panel_adoption_animal_complete(
        shelter_id: int,
        animal_id: int,
        get_animal: GetAnimalProfileForManagementQuery,
        complete: CompleteAnimalAdoptionCommand,
    ):
        # Sprawdź czy zwierzę należy do placówki
        animal = get_animal.execute(shelter_id, animal_id)
        if animal is None:
            abort(404)

        data = read_complete_form()
        try:
            complete.execute(
                actor_id=g.user["id"],
                shelter_id=shelter_id,
                animal_id=animal_id,
                adopted_at=data["adopted_at"],
                application_id=data["application_id"],
                notes=data["notes"],
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e), "error")
                return {"animal": animal}
            raise

        flash("Adopcja zakończona. Zwierzę usunięte z katalogu.", "success")
        return redirect(
            url_for("panel_animal_details", shelter_id=shelter_id, animal_id=animal_id),
            code=303,
        )