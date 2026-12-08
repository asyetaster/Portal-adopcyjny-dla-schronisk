from flask import Flask, abort, current_app, flash, redirect, url_for

from auth import admin_required
from operations.donation.GetDonationForAdminQuery import GetDonationForAdminQuery
from payments.sync import sync_payment
from routes.donation import gateway


def register(app: Flask) -> None:
    @app.post("/admin/donations/<int:donation_id>/sync")
    @admin_required
    def admin_donation_sync(donation_id: int):
        """Pobiera stan płatności od operatora (gdy powiadomienie nie dotarło).

        Bez ``@page``: zapytanie do operatora idzie poza transakcją, a zdarzenia
        zapisuje ``sync_payment`` w krótkich transakcjach.
        """
        engine = current_app.extensions["db_engine"]
        with engine.connect() as connection:
            with connection.begin():
                donation = GetDonationForAdminQuery(connection).execute(donation_id)
        if donation is None:
            abort(404)
        if not donation["provider_payment_id"]:
            flash("Ta wpłata nie ma płatności u operatora.")
        else:
            results = sync_payment(engine, gateway(), donation["provider_payment_id"])
            changed = results.count("applied")
            flash(f"Sprawdzono u operatora. Zmian statusu: {changed}.")
        return redirect(url_for("admin_donation_details", donation_id=donation_id), code=303)
