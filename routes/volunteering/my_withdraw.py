from flask import Flask, flash, g, redirect, request, url_for

from auth import login_required
from operations.volunteering.WithdrawVolunteerApplicationCommand import WithdrawVolunteerApplicationCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/account/volunteering/<int:application_id>/withdraw")
    @login_required
    @page("account/volunteering/details.html", write=True)
    def account_volunteering_withdraw(application_id: int, withdraw: WithdrawVolunteerApplicationCommand):
        withdraw.execute(
            user_id=g.user["id"], application_id=application_id, reason=request.form.get("reason", "")
        )
        flash("Zgłoszenie wycofane.")
        return redirect(url_for("account_volunteering_details", application_id=application_id), code=303)
