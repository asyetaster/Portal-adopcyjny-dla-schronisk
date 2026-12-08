from flask import Flask, flash, g, redirect, request, url_for

from auth import admin_required
from operations.donation.RequestDonationRefundCommand import RequestDonationRefundCommand
from operations.errors import BusinessRuleError
from payments import PaymentGatewayError
from routes.donation import gateway, parse_pln, safe_local_url
from web import page


def register(app: Flask) -> None:
    @app.post("/admin/donations/<int:donation_id>/refund")
    @admin_required
    @page("admin/donations/details.html", write=True)
    def admin_donation_refund(donation_id: int, request_refund: RequestDonationRefundCommand):
        amount = parse_pln(request.form.get("amount", ""), "Kwota zwrotu")
        provider_payment_id = request_refund.execute(
            actor_id=g.user["id"], donation_id=donation_id, amount=amount
        )
        try:
            redirect_url = gateway().start_refund(provider_payment_id, amount)
        except PaymentGatewayError as exc:
            raise BusinessRuleError(f"{exc} Zwrot nie został zlecony.")
        # Status zmieni dopiero potwierdzenie operatora (webhook albo odpytanie).
        flash("Zwrot zlecony. Status wpłaty zmieni się po potwierdzeniu operatora.")
        if redirect_url:
            return redirect(safe_local_url(redirect_url), code=303)
        return redirect(url_for("admin_donation_details", donation_id=donation_id), code=303)
