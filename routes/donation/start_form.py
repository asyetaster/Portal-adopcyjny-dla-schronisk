from flask import Flask, abort, request

from auth import login_required
from operations.donation.GetDonationOptionsQuery import GetDonationOptionsQuery
from web import page


def register(app: Flask) -> None:
    @app.get("/donate")
    @login_required
    @page("donations/start.html")
    def donation_start_form(get_options: GetDonationOptionsQuery):
        shelter_id = request.args.get("shelter_id", 0, type=int)
        animal_id = request.args.get("animal_id", 0, type=int)
        options = get_options.execute(shelter_id, animal_id)
        if options is None:
            abort(404)
        return {"options": options}
