from flask import Flask, flash, g, redirect, url_for

from auth import shelter_required
from operations.shelter.RevokeShelterInvitationCommand import RevokeShelterInvitationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/invitations/<int:invitation_id>/revoke")
    @shelter_required(manager=True, write=True)
    @page("panel/employees/list.html", write=True)
    def panel_invitation_revoke(
        shelter_id: int, invitation_id: int, revoke: RevokeShelterInvitationCommand
    ):
        revoke.execute(actor_id=g.user["id"], shelter_id=shelter_id, invitation_id=invitation_id)
        flash("Anulowano zaproszenie.")
        return redirect(url_for("panel_employees", shelter_id=shelter_id), code=303)
