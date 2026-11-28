from flask import Flask, abort, flash, g, redirect, request, url_for

from auth import login_required
from operations.user import MAX_EMAIL_LENGTH
from operations.user.RequestEmailChangeCommand import RequestEmailChangeCommand
from routes.user import EMAIL_PATTERN, read_required_text
from web import page


def register(app: Flask) -> None:
    @app.post("/account/email")
    @login_required
    @page("account/profile.html", write=True)
    def account_email_update(request_change: RequestEmailChangeCommand):
        email = read_required_text("email", "E-mail", MAX_EMAIL_LENGTH)
        if not EMAIL_PATTERN.fullmatch(email):
            abort(400, description="Podaj poprawny adres e-mail")

        request_change.execute(
            g.user["id"],
            email=email,
            current_password=request.form.get("current_password", ""),
            base_url=request.host_url,
        )

        flash(
            f"Wysłaliśmy link potwierdzający na adres {email}. "
            "Adres zmieni się dopiero po kliknięciu w ten link."
        )
        return redirect(url_for("account_profile"), code=303)
