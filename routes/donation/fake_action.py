import uuid

from flask import Flask, abort, flash, g, redirect, request, url_for

from auth import login_required
from operations.common import now_utc
from operations.donation.ApplyPaymentStatusUpdateCommand import ApplyPaymentStatusUpdateCommand
from operations.donation.GetDonationForOperatorQuery import GetDonationForOperatorQuery
from payments import PaymentEvent, backend_name
from routes.donation import gateway
from web import page

RESULT_MESSAGES = {
    "applied": "Operator wysłał powiadomienie: status wpłaty zmieniony.",
    "duplicate": "Operator wysłał to samo powiadomienie ponownie: nic się nie zmieniło.",
    "ignored": "Operator wysłał powiadomienie, ale nie zmienia ono statusu wpłaty.",
}


def register(app: Flask) -> None:
    if backend_name(app.config) != "fake":
        return

    @app.post("/fake-operator/pay/<provider_payment_id>")
    @login_required
    @page("donations/fake_operator.html", write=True)
    def fake_operator_action(
        provider_payment_id: str,
        get_donation: GetDonationForOperatorQuery,
        apply_update: ApplyPaymentStatusUpdateCommand,
    ):
        donation = get_donation.execute(provider_payment_id)
        if donation is None or (donation["user_id"] != g.user["id"] and not g.user["is_admin"]):
            abort(404)

        event = _event_for(request.form.get("action", ""), donation)
        if event is None:
            abort(400)

        # Ta sama droga co prawdziwe powiadomienie: podpis → weryfikacja → operacja.
        fake = gateway()
        body, headers = fake.build_notification(event)
        for verified in fake.verify_webhook(body, headers):
            flash(RESULT_MESSAGES[apply_update.execute(**verified.as_kwargs())])

        if request.form.get("action") in ("pay", "reject", "cancel"):
            return redirect(url_for("donation_return", donation_id=donation["id"]), code=303)
        return redirect(
            url_for("fake_operator_pay", provider_payment_id=provider_payment_id), code=303
        )


def _event_for(action: str, donation: dict) -> PaymentEvent | None:
    ppid = donation["provider_payment_id"]
    if action == "resend":
        last = donation["last_event"]
        if last is None:
            return None
        return PaymentEvent(
            provider_event_id=last["provider_event_id"], provider_payment_id=ppid,
            status=last["status"], refunded_amount=last["refunded_amount"],
            occurred_at=last["occurred_at"],
        )

    statuses = {"pay": "Succeeded", "reject": "Failed", "cancel": "Cancelled"}
    refunded = 0
    if action in statuses:
        status = statuses[action]
    elif action == "refund_half":
        status, refunded = "PartiallyRefunded", max(donation["refunded_amount"], donation["amount"] // 2)
    elif action == "refund_full":
        status, refunded = "Refunded", donation["amount"]
    elif action == "refund_amount":
        amount = request.form.get("refund_amount", 0, type=int)
        status, refunded = "PartiallyRefunded", donation["refunded_amount"] + amount
    else:
        return None
    return PaymentEvent(
        provider_event_id=f"fake-evt-{uuid.uuid4().hex}", provider_payment_id=ppid,
        status=status, refunded_amount=refunded, occurred_at=now_utc(),
    )
