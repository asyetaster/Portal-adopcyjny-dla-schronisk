from flask import Flask, abort, flash, g, redirect, url_for

from auth import shelter_required
from operations.adoption.GetAdoptionApplicationQuery import GetAdoptionApplicationQuery
from operations.adoption.CloseAdoptionApplicationWithoutAdoptionCommand import (
    CloseAdoptionApplicationWithoutAdoptionCommand,
)
from routes.panel.adoption import read_close_form
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/applications/<int:application_id>/close")
    @shelter_required()
    @page("panel/applications/details.html", write=True)
    def panel_adoption_application_close(
        shelter_id: int,
        application_id: int,
        get_application: GetAdoptionApplicationQuery,
        close_application: CloseAdoptionApplicationWithoutAdoptionCommand,
    ):
        # Sprawdź czy zgłoszenie należy do placówki
        application = get_application.execute(
            application_id=application_id, shelter_id=shelter_id
        )
        if application is None:
            abort(404)

        data = read_close_form()
        try:
            close_application.execute(
                actor_id=g.user["id"],
                shelter_id=shelter_id,
                application_id=application_id,
                reason=data["reason"],
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e), "error")
                application = get_application.execute(
                    application_id=application_id, shelter_id=shelter_id
                )
                return {"application": application}
            raise

        flash("Zgłoszenie zamknięte bez adopcji.", "success")
        return redirect(
            url_for(
                "panel_adoption_application_details",
                shelter_id=shelter_id,
                application_id=application_id,
            ),
            code=303,
        )