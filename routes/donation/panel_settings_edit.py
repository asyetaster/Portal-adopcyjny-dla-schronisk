from flask import Flask

from auth import shelter_required
from operations.donation.GetDonationSettingsQuery import GetDonationSettingsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/panel/shelters/<int:shelter_id>/donations/settings")
    @shelter_required(manager=True)
    @page("panel/donations/settings.html")
    def panel_donation_settings_edit(shelter_id: int, get_settings: GetDonationSettingsQuery):
        return {"settings": get_settings.execute(shelter_id)}
