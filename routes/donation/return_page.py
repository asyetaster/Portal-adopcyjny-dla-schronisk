from flask import Flask, abort, current_app, g

from auth import login_required
from operations.donation.GetDonationStatusQuery import GetDonationStatusQuery
from payments.sync import sync_payment
from routes.donation import gateway
from web import page


def register(app: Flask) -> None:
    @page("donations/return.html")
    def render(donation_id: int, get_status: GetDonationStatusQuery):
        donation = get_status.execute(g.user["id"], donation_id)
        if donation is None:
            abort(404)
        return {"donation": donation}

    @app.get("/donations/<int:donation_id>/return")
    @login_required
    def donation_return(donation_id: int):
        """Powrót od operatora. Sam powrót **nie potwierdza** płatności (AC-024):

        dla ``Pending`` pytamy operatora o stan (zweryfikowana informacja
        operatora, ta sama ścieżka co webhook), a potem pokazujemy status.
        Zapytanie idzie poza transakcją strony, więc nie blokuje bazy.
        """
        engine = current_app.extensions["db_engine"]
        with engine.connect() as connection:
            with connection.begin():
                donation = GetDonationStatusQuery(connection).execute(g.user["id"], donation_id)
        if donation is None:
            abort(404)
        if donation["status"] == "Pending" and donation["provider_payment_id"]:
            sync_payment(engine, gateway(), donation["provider_payment_id"])
        return render(donation_id=donation_id)
