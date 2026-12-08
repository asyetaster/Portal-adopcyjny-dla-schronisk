import logging

from flask import Flask, Response, request

from operations.donation.ApplyPaymentStatusUpdateCommand import ApplyPaymentStatusUpdateCommand
from operations.errors import BusinessRuleError, NotFoundError
from payments import InvalidWebhookError, PaymentGatewayError
from routes.donation import gateway
from web import page

logger = logging.getLogger(__name__)


def register(app: Flask) -> None:
    @app.post("/payments/webhook")
    @page("donations/return.html", write=True)  # szablon nieużywany: zawsze Response
    def payments_webhook(apply_update: ApplyPaymentStatusUpdateCommand):
        """Powiadomienie operatora. Status zmienia się tylko po poprawnym podpisie."""
        try:
            events = gateway().verify_webhook(request.get_data(), request.headers)
        except InvalidWebhookError as exc:
            logger.warning("Odrzucone powiadomienie operatora: %s", exc)
            return Response("invalid signature", status=400, mimetype="text/plain")
        except PaymentGatewayError:
            # Operator ponowi powiadomienie, gdy nie dostanie 2xx.
            return Response("try again", status=503, mimetype="text/plain")

        for event in events:
            try:
                result = apply_update.execute(**event.as_kwargs())
            except (NotFoundError, BusinessRuleError) as exc:
                # Ponawianie nic tu nie zmieni, więc potwierdzamy odbiór.
                logger.warning("Zdarzenie %s pominięte: %s", event.provider_event_id, exc)
                continue
            logger.info("Zdarzenie %s: %s", event.provider_event_id, result)
        return Response("OK", status=200, mimetype="text/plain")

    # Operator nie zna tokenu CSRF; autentyczność daje podpis powiadomienia.
    app.extensions["csrf"].exempt(payments_webhook)
