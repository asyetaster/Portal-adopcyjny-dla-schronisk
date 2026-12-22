from flask import Flask, abort, flash, g, redirect, url_for

from auth import shelter_required
from operations.animal.GetAnimalProfileForManagementQuery import (
    GetAnimalProfileForManagementQuery,
)
from operations.adoption.StartAnimalAdoptionProcessCommand import (
    StartAnimalAdoptionProcessCommand,
)
from web import page
from routes.panel.adoption import read_start_process_form


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/animals/<int:animal_id>/adoption/start")
    @shelter_required()
    @page("panel/animals/details.html", write=True)
    def panel_adoption_animal_start_process(
        shelter_id: int,
        animal_id: int,
        get_animal: GetAnimalProfileForManagementQuery,
        start_process: StartAnimalAdoptionProcessCommand,
    ):
        # Sprawdź czy zwierzę należy do placówki
        animal = get_animal.execute(shelter_id, animal_id)
        if animal is None:
            abort(404)

        # Z formularza zgłoszenia trafia application_id > 0 (proces przez
        # portal); z karty zwierzęcia formularz go nie wysyła i proces jest
        # poza portalem.
        data = read_start_process_form()
        try:
            start_process.execute(
                actor_id=g.user["id"],
                shelter_id=shelter_id,
                animal_id=animal_id,
                application_id=data["application_id"],
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e), "error")
                return {"animal": animal}
            raise

        flash("Proces adopcyjny rozpoczęty. Zwierzę usunięte z katalogu.", "success")
        return redirect(
            url_for("panel_animal_details", shelter_id=shelter_id, animal_id=animal_id),
            code=303,
        )