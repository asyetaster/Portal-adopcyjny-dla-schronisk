from flask import Flask, abort, g, redirect, request, url_for

from auth import login_required
from operations.donation.GetDonationOptionsQuery import GetDonationOptionsQuery
from operations.donation.SetDonationProviderPaymentCommand import (
    SetDonationProviderPaymentCommand,
)
from operations.donation.StartDonationCommand import StartDonationCommand
from operations.errors import BusinessRuleError
from payments import PaymentGatewayError
from routes.donation import customer_ip, gateway, notify_url, parse_pln, safe_local_url
from web import page


def register(app: Flask) -> None:
    @app.post("/donate")
    @login_required
    @page("donations/start.html", write=True)
    def donation_start(
        get_options: GetDonationOptionsQuery,
        start: StartDonationCommand,
        set_payment: SetDonationProviderPaymentCommand,
    ):
        shelter_id = request.form.get("shelter_id", 0, type=int)
        animal_id = request.form.get("animal_id", 0, type=int)
        if not shelter_id:
            abort(400)
        if request.form.get("accept_terms") != "1":
            raise BusinessRuleError("Zaakceptuj zasady wsparcia.")
        raw = request.form.get("amount", "")
        if raw == "custom":
            raw = request.form.get("custom_amount", "")
        amount = parse_pln(raw)

        donation_id = start.execute(
            user_id=g.user["id"], shelter_id=shelter_id, amount=amount, animal_id=animal_id,
        )
        options = get_options.execute(shelter_id, animal_id)
        description = f"Wsparcie: {options['recipient_name']}"
        if options["animal_name"]:
            description += f" (dla: {options['animal_name']})"

        # Płatność zakładamy w tej samej transakcji: gdy operator nie odpowie,
        # wyjątek wycofa także wpis Pending.
        try:
            provider_payment_id, redirect_url = gateway().create_payment(
                donation_id=donation_id,
                amount=amount,
                description=description,
                return_url=url_for("donation_return", donation_id=donation_id, _external=True),
                notify_url=notify_url(),
                customer_ip=customer_ip(),
            )
        except PaymentGatewayError as exc:
            raise BusinessRuleError(f"{exc} Spróbuj ponownie za chwilę.")
        set_payment.execute(donation_id=donation_id, provider_payment_id=provider_payment_id)
        return redirect(safe_local_url(redirect_url), code=303)
