from flask import Flask, abort, flash, g, redirect, url_for

from auth import shelter_required
from operations.adoption.GetAdoptionApplicationQuery import GetAdoptionApplicationQuery
from operations.adoption.SendAdoptionApplicationMessageCommand import (
    SendAdoptionApplicationMessageCommand,
)
from routes.panel.adoption import read_message_form
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/applications/<int:application_id>/message")
    @shelter_required()
    @page("panel/applications/details.html", write=True)
    def panel_adoption_application_message(
        shelter_id: int,
        application_id: int,
        get_application: GetAdoptionApplicationQuery,
        send_message: SendAdoptionApplicationMessageCommand,
    ):
        application = get_application.execute(
            application_id=application_id, shelter_id=shelter_id
        )
        if application is None:
            abort(404)

        data = read_message_form()
        try:
            send_message.execute(
                actor_id=g.user["id"],
                shelter_id=shelter_id,
                application_id=application_id,
                message=data["message"],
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

        flash("Wiadomość wysłana do kandydata.", "success")
        return redirect(
            url_for(
                "panel_adoption_application_details",
                shelter_id=shelter_id,
                application_id=application_id,
            ),
            code=303,
        )
