from flask import Flask, abort, g, request

from auth import login_required
from operations.donation.GetDonationForOperatorQuery import GetDonationForOperatorQuery
from payments import backend_name
from web import page


def register(app: Flask) -> None:
    if backend_name(app.config) != "fake":
        return  # strona fałszywego operatora istnieje tylko przy PAYMENT_BACKEND=fake

    @app.get("/fake-operator/pay/<provider_payment_id>")
    @login_required
    @page("donations/fake_operator.html")
    def fake_operator_pay(provider_payment_id: str, get_donation: GetDonationForOperatorQuery):
        donation = get_donation.execute(provider_payment_id)
        if donation is None or (donation["user_id"] != g.user["id"] and not g.user["is_admin"]):
            abort(404)
        refund_request = request.args.get("refund", 0, type=int)
        available = donation["amount"] - donation["refunded_amount"]
        if not 0 < refund_request <= available:
            refund_request = 0
        return {"donation": donation, "refund_request": refund_request}
