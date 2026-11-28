"""Potwierdzenie zmiany e-maila linkiem z maila.

Bez ``@login_required``: uprawnieniem jest token z linku (link może otworzyć
np. administrator w podglądzie maili). GET tylko pokazuje przycisk, zmianę
robi POST - skanery poczty i podglądy linków wysyłają GET.
"""

from flask import Flask

from operations.errors import NotFoundError
from operations.user import EMAIL_CHANGE_CONFIRM_PATH
from operations.user.ConfirmEmailChangeCommand import (
    INVALID_LINK_MESSAGE,
    ConfirmEmailChangeCommand,
)
from operations.user.GetEmailChangeRequestQuery import GetEmailChangeRequestQuery
from web import page


def register(app: Flask) -> None:
    @app.get(EMAIL_CHANGE_CONFIRM_PATH + "<token>")
    @page("account/email_confirm.html")
    def account_email_confirm(token: str, get_request: GetEmailChangeRequestQuery):
        change = get_request.execute(token)
        if change is None:
            raise NotFoundError(INVALID_LINK_MESSAGE)
        return {"change": change, "token": token, "confirmed_email": None}

    @app.post(EMAIL_CHANGE_CONFIRM_PATH + "<token>")
    @page("account/email_confirm.html", write=True)
    def account_email_confirm_submit(token: str, confirm: ConfirmEmailChangeCommand):
        return {"change": None, "token": token, "confirmed_email": confirm.execute(token)}
