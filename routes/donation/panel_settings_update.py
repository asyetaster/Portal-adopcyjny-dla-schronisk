from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.donation.ConfigureShelterDonationSettingsCommand import (
    ConfigureShelterDonationSettingsCommand,
)
from routes.donation import parse_pln, parse_pln_list
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/donations/settings")
    @shelter_required(manager=True, write=True)
    @page("panel/donations/settings.html", write=True)
    def panel_donation_settings_update(
        shelter_id: int, configure: ConfigureShelterDonationSettingsCommand
    ):
        form = request.form
        max_raw = form.get("max_amount", "").strip()
        configure.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            recipient_name=form.get("recipient_name", ""),
            provider_recipient_id=form.get("provider_recipient_id", ""),
            suggested_amounts=parse_pln_list(form.get("suggested_amounts", "")),
            min_amount=parse_pln(form.get("min_amount", ""), "Kwota minimalna"),
            max_amount=parse_pln(max_raw, "Kwota maksymalna") if max_raw else 0,
            allow_custom_amount=form.get("allow_custom_amount") == "1",
            terms_text=form.get("terms_text", ""),
            support_contact=form.get("support_contact", ""),
            fees_info=form.get("fees_info", ""),
        )
        flash("Zapisano ustawienia wpłat.")
        return redirect(url_for("panel_donation_settings_edit", shelter_id=shelter_id), code=303)
