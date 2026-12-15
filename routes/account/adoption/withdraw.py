from flask import Flask, abort, flash, g, redirect, request, url_for

from auth import login_required
from operations.adoption.GetAdoptionApplicationQuery import GetAdoptionApplicationQuery
from operations.adoption.WithdrawAdoptionApplicationCommand import (
    WithdrawAdoptionApplicationCommand,
)
from web import page


def register(app: Flask) -> None:
    @app.post("/account/applications/<int:application_id>/withdraw")
    @login_required
    @page("account/applications/details.html", write=True)
    def adoption_application_withdraw(
        application_id: int,
        get_application: GetAdoptionApplicationQuery,
        withdraw_application: WithdrawAdoptionApplicationCommand,
    ):
        # Sprawdź czy zgłoszenie należy do użytkownika
        application = get_application.execute(
            application_id=application_id, user_id=g.user["id"]
        )
        if application is None:
            abort(404)

        reason = request.form.get("reason", "").strip()
        try:
            withdraw_application.execute(
                user_id=g.user["id"], application_id=application_id, reason=reason
            )
        except Exception as e:
            from operations.errors import BusinessRuleError
            if isinstance(e, BusinessRuleError):
                flash(str(e))
                # Re-render details page
                application = get_application.execute(
                    application_id=application_id, user_id=g.user["id"]
                )
                return {"application": application, "error": str(e)}, 400
            raise

        flash("Zgłoszenie zostało wycofane.", "success")
        return redirect(
            url_for("adoption_application_details", application_id=application_id),
            code=303,
        )