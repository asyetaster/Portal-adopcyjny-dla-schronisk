"""Fałszywy operator płatności: do testów, demo bez internetu i pracy lokalnej.

Strona ``/fake-operator/pay/<provider_payment_id>`` (``routes/donation/fake_*.py``)
udaje stronę operatora. Jej przyciski budują zdarzenie podpisane HMAC-SHA256
kluczem ``SECRET_KEY`` (``build_notification``) i przepuszczają je przez tę
samą ścieżkę co prawdziwy webhook (``verify_webhook`` + ``ApplyPaymentStatusUpdateCommand``).
"""

import hashlib
import hmac
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass

from payments import InvalidWebhookError, PaymentEvent, setting

SIGNATURE_HEADER = "X-Fake-Operator-Signature"
STATUSES = ("Pending", "Succeeded", "Failed", "Cancelled", "PartiallyRefunded", "Refunded")


@dataclass
class FakeGateway:
    secret_key: str
    name: str = "fake"

    @classmethod
    def from_settings(cls, settings: Mapping | None) -> "FakeGateway":
        secret = setting(settings, "SECRET_KEY")
        if not secret:
            raise RuntimeError("Fałszywy operator wymaga SECRET_KEY (podpis zdarzeń).")
        return cls(secret_key=secret)

    # --- Interfejs bramki ----------------------------------------------------

    def create_payment(
        self, *, donation_id: int, amount: int, description: str,
        return_url: str, notify_url: str, customer_ip: str,
    ) -> tuple[str, str]:
        provider_payment_id = f"fake-{uuid.uuid4().hex}"
        return provider_payment_id, f"/fake-operator/pay/{provider_payment_id}"

    def verify_webhook(self, body: bytes, headers: Mapping[str, str]) -> list[PaymentEvent]:
        signature = _header(headers, SIGNATURE_HEADER)
        if not signature or not hmac.compare_digest(signature, self._sign(body)):
            raise InvalidWebhookError("Zły podpis powiadomienia.")
        try:
            data = json.loads(body)
            event = PaymentEvent(
                provider_event_id=str(data["event_id"]),
                provider_payment_id=str(data["payment_id"]),
                status=str(data["status"]),
                refunded_amount=int(data["refunded_amount"]),
                occurred_at=str(data["occurred_at"]),
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise InvalidWebhookError("Nieznany format powiadomienia.") from exc
        if event.status not in STATUSES:
            raise InvalidWebhookError("Nieznany status w powiadomieniu.")
        return [event]

    def fetch_status(self, provider_payment_id: str) -> list[PaymentEvent]:
        # Fałszywy operator nie ma własnego stanu: wszystko przychodzi webhookiem.
        return []

    def start_refund(self, provider_payment_id: str, amount: int) -> str | None:
        # Zwrot „u operatora” potwierdza się przyciskiem na jego stronie.
        return f"/fake-operator/pay/{provider_payment_id}?refund={amount}"

    # --- Strona fałszywego operatora -----------------------------------------

    def build_notification(self, event: PaymentEvent) -> tuple[bytes, dict[str, str]]:
        """Treść i nagłówki powiadomienia, jakie wysłałby operator."""
        body = json.dumps(
            {
                "event_id": event.provider_event_id,
                "payment_id": event.provider_payment_id,
                "status": event.status,
                "refunded_amount": event.refunded_amount,
                "occurred_at": event.occurred_at,
            },
            sort_keys=True,
        ).encode()
        return body, {SIGNATURE_HEADER: self._sign(body), "Content-Type": "application/json"}

    def _sign(self, body: bytes) -> str:
        return hmac.new(self.secret_key.encode(), body, hashlib.sha256).hexdigest()


def _header(headers: Mapping[str, str], name: str) -> str:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return ""
