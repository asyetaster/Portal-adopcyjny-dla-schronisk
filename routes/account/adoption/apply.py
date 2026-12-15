from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.adoption.SubmitAdoptionApplicationCommand import (
    SubmitAdoptionApplicationCommand,
)
from operations.animal.GetAnimalProfileQuery import GetAnimalProfileQuery
from operations.adoption.EvaluateAnimalCompatibilityQuery import (
    EvaluateAnimalCompatibilityQuery,
)
from routes.account.adoption import read_apply_form
from web import page


def register(app: Flask) -> None:
    @app.post("/animals/<int:animal_id>/apply")
    @login_required
    @page("public/animals/apply.html", write=True)
    def adoption_apply(
        animal_id: int,
        submit_application: SubmitAdoptionApplicationCommand,
        get_animal: GetAnimalProfileQuery,
        eval_compat: EvaluateAnimalCompatibilityQuery,
    ):
        data = read_apply_form()
        try:
            application_id = submit_application.execute(
                user_id=g.user["id"],
                animal_id=animal_id,
                **data,
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e), "error")
                # Re-render form with data
                animal = get_animal.execute(animal_id, viewer_id=g.user["id"])
                compatibility = None
                has_profile = False
                if g.user:
                    compat_result = eval_compat.execute(g.user["id"], animal_id)
                    compatibility = compat_result["items"]
                    has_profile = compat_result["has_profile"]
                return {"animal": animal, "compatibility": compatibility, "has_profile": has_profile}
            raise

        flash("Zgłoszenie adopcyjne zostało wysłane.", "success")
        return redirect(
            url_for("adoption_application_details", application_id=application_id),
            code=303,
        )