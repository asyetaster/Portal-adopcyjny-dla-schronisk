from flask import Flask, flash, redirect, request, url_for

from operations.user.RegisterUserCommand import RegisterUserCommand
from routes.user import read_register_form
from web import page


def register(app: Flask) -> None:
    @app.post("/register")
    @page("register.html", write=True)
    def register_submit(register_user: RegisterUserCommand):
        data = read_register_form()
        invite_token = request.form.get("invite", "")
        register_user.execute(**data, invitation_token=invite_token)

        if invite_token:
            flash(
                "Konto zostało założone i dołączono Cię do personelu placówki. "
                "Możesz się zalogować."
            )
        else:
            flash("Konto zostało założone. Możesz się zalogować.")
        return redirect(url_for("login"), code=303)
