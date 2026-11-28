from flask import Flask, flash, g, redirect, request, url_for

from operations.shelter import INVALID_INVITATION_MESSAGE
from operations.shelter.GetShelterInvitationQuery import GetShelterInvitationQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/register")
    @page("register.html")
    def register_form(get_invitation: GetShelterInvitationQuery):
        if g.user is not None:
            return redirect(url_for("home"))

        # ?invite=<token> - link z zaproszenia do personelu placówki.
        token = request.args.get("invite", "")
        if not token:
            return {"invitation": None, "invite_token": ""}

        invitation = get_invitation.execute(token)
        if invitation is None:
            flash(INVALID_INVITATION_MESSAGE + " Możesz założyć zwykłe konto.")
            return {"invitation": None, "invite_token": ""}
        if invitation["account_exists"]:
            flash(
                f"Konto z adresem {invitation['email']} już istnieje. Zaloguj się "
                "i poproś kierownika placówki o ponowne dodanie do personelu."
            )
            return redirect(url_for("login"), code=303)
        return {"invitation": invitation, "invite_token": token}
