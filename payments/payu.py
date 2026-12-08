"""PayU (sandbox albo produkcja) przez ``python-getpaid-core`` + ``python-getpaid-payu``.

Z getpaid używamy tylko warstwy komunikacji: ``PayUProcessor`` (zamówienie,
podpis i treść powiadomień, odpytanie statusu, zwrot) oraz ``PayUClient``
(lista zwrotów). ``PaymentFlow`` / ``PaymentRepository`` z core nie są
potrzebne: stan wpłaty prowadzą nasze operacje (``ApplyPaymentStatusUpdateCommand``).

Biblioteka jest asynchroniczna, a aplikacja (Flask + ``@page``) synchroniczna,
więc każde wywołanie idzie przez ``asyncio.run``.

Kwoty: w aplikacji grosze (``int``), w getpaid złote (``Decimal``).

Id zdarzeń są budowane tutaj, a nie brane z biblioteki: biblioteka nadaje
webhookowi i odpytaniu różne id (``order:…`` / ``poll:…``), a my chcemy,
żeby ta sama informacja z obu kanałów zapisała się raz (AC-025).
"""

import asyncio
import json
import logging
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import httpx
from getpaid_core.enums import PaymentEvent as CoreEvent
from getpaid_core.exceptions import GetPaidException, InvalidCallbackError
from getpaid_payu.processor import PayUProcessor

from payments import (
    InvalidWebhookError,
    PaymentEvent,
    PaymentGatewayError,
    setting,
)

logger = logging.getLogger(__name__)

CURRENCY = "PLN"
REFUND_FINALIZED = "FINALIZED"


def to_major(amount: int) -> Decimal:
    return (Decimal(amount) / 100).quantize(Decimal("0.01"))


def to_minor(amount: Decimal | str | int | float) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _now() -> str:
    # Import lokalny: payments nie powinno ładować operations przy imporcie pakietu.
    from operations.common import now_utc

    return now_utc()


# --- Obiekty spełniające protokoły Order / Payment z getpaid_core ------------

@dataclass
class _Order:
    amount: Decimal
    description: str
    return_url: str = ""

    def get_total_amount(self) -> Decimal:
        return self.amount

    def get_buyer_info(self) -> dict:
        # Celowo pusto: nie przekazujemy operatorowi danych osobowych darczyńcy.
        return {}

    def get_description(self) -> str:
        return self.description

    def get_currency(self) -> str:
        return CURRENCY

    def get_items(self) -> list[dict]:
        return [{"name": self.description, "unit_price": self.amount, "quantity": 1}]

    def get_return_url(self, success: bool | None = None) -> str:
        return self.return_url


@dataclass
class _Payment:
    id: str
    external_id: str | None = None
    amount_required: Decimal = Decimal("0")
    description: str | None = None
    return_url: str = ""
    currency: str = CURRENCY
    status: str = "new"
    backend: str = "payu"
    amount_paid: Decimal = Decimal("0")
    amount_locked: Decimal = Decimal("0")
    amount_refunded: Decimal = Decimal("0")
    fraud_status: str = "unknown"
    fraud_message: str = ""
    provider_data: dict[str, Any] = field(default_factory=dict)

    @property
    def order(self) -> _Order:
        return _Order(self.amount_required, self.description or "", self.return_url)


# --- Bramka ---------------------------------------------------------------------

@dataclass
class PayUGateway:
    config: dict
    name: str = "payu"

    @classmethod
    def from_settings(cls, settings: Mapping | None) -> "PayUGateway":
        values = {
            "pos_id": setting(settings, "PAYU_POS_ID"),
            "second_key": setting(settings, "PAYU_SECOND_KEY"),
            "oauth_id": setting(settings, "PAYU_OAUTH_ID"),
            "oauth_secret": setting(settings, "PAYU_OAUTH_SECRET"),
        }
        missing = [f"PAYU_{k.upper()}" for k, v in values.items() if not v]
        if missing:
            raise RuntimeError(
                "PAYMENT_BACKEND=payu wymaga ustawień: " + ", ".join(missing)
                + " (dane testowego POS są w .env.example)."
            )
        values["sandbox"] = setting(settings, "PAYU_SANDBOX", "1") not in ("0", "false", "False")
        return cls(config=values)

    # --- Interfejs bramki ----------------------------------------------------

    def create_payment(
        self, *, donation_id: int, amount: int, description: str,
        return_url: str, notify_url: str, customer_ip: str,
    ) -> tuple[str, str]:
        # extOrderId musi być unikalny w całym POS; publiczny testowy POS
        # dzielą wszyscy jego użytkownicy, więc samo id wpłaty nie wystarczy.
        payment = _Payment(
            id=f"lwl-{donation_id}-{uuid.uuid4().hex[:10]}",
            amount_required=to_major(amount),
            description=description[:100],
            return_url=return_url,
        )
        config = {**self.config, "continue_url": return_url}
        if notify_url:
            config["notify_url"] = notify_url

        async def call(processor: PayUProcessor):
            return await processor.prepare_transaction(customer_ip=customer_ip or "127.0.0.1")

        result = self._run(payment, call, config=config)
        if not result.external_id or not result.redirect_url:
            raise PaymentGatewayError("PayU nie zwrócił identyfikatora zamówienia.")
        return str(result.external_id), str(result.redirect_url)

    def verify_webhook(self, body: bytes, headers: Mapping[str, str]) -> list[PaymentEvent]:
        try:
            data = json.loads(body)
            order = data.get("order") or {}
            order_id = str(order.get("orderId") or data["orderId"])
            ext_order_id = str(order.get("extOrderId") or data.get("extOrderId") or "")
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise InvalidWebhookError("Nieznany format powiadomienia PayU.") from exc

        payment = _Payment(id=ext_order_id, external_id=order_id)

        async def call(processor: PayUProcessor):
            await processor.verify_callback(data, dict(headers), raw_body=body)
            return await processor.handle_callback(data, dict(headers))

        try:
            update = self._run(payment, call)
        except InvalidCallbackError as exc:
            raise InvalidWebhookError(str(exc)) from exc
        if update is None:
            return []  # NEW, PENDING itp. - nic do zapisania
        return self._events(order_id, update.payment_event)

    def fetch_status(self, provider_payment_id: str) -> list[PaymentEvent]:
        payment = _Payment(id="", external_id=provider_payment_id)

        async def call(processor: PayUProcessor):
            return await processor.fetch_payment_status()

        update = self._run(payment, call)
        if update is None:
            return []
        events = self._events(provider_payment_id, update.payment_event)
        if update.payment_event == CoreEvent.PAYMENT_CAPTURED:
            # Zwroty, których powiadomienie mogło nie dotrzeć (brak tunelu).
            refund = self._refund_event(provider_payment_id)
            if refund:
                events.append(refund)
        return events

    def start_refund(self, provider_payment_id: str, amount: int) -> str | None:
        payment = _Payment(id="", external_id=provider_payment_id)

        async def call(processor: PayUProcessor):
            return await processor.start_refund(
                to_major(amount), description="Zwrot wpłaty"
            )

        self._run(payment, call)
        return None

    # --- Pomocnicze ------------------------------------------------------------

    def _events(self, order_id: str, core_event: str) -> list[PaymentEvent]:
        if core_event == CoreEvent.PAYMENT_CAPTURED:
            return [self._event(f"payu:{order_id}:COMPLETED", order_id, "Succeeded")]
        if core_event == CoreEvent.FAILED:
            return [self._event(f"payu:{order_id}:CANCELED", order_id, "Cancelled")]
        if core_event in (CoreEvent.REFUND_CONFIRMED, CoreEvent.REFUND_CANCELLED):
            refund = self._refund_event(order_id)
            return [refund] if refund else []
        # LOCKED (WAITING_FOR_CONFIRMATION) dotyczy POS bez automatycznego
        # odbioru płatności - dla nas to nadal „oczekuje”.
        return []

    def _refund_event(self, order_id: str) -> PaymentEvent | None:
        """Zdarzenie ze **skumulowaną** sumą zakończonych zwrotów (idempotentne)."""

        async def call(processor: PayUProcessor):
            return await processor._get_client().get_refunds(order_id)

        response = self._run(_Payment(id="", external_id=order_id), call)
        refunds = response.get("refunds", []) if isinstance(response, dict) else response
        total = sum(
            to_minor(r.get("amount", 0))
            for r in refunds or []
            if r.get("status") == REFUND_FINALIZED
        )
        if total <= 0:
            return None
        # Status (część / całość) ustala ApplyPaymentStatusUpdateCommand po kwocie wpłaty.
        return self._event(f"payu:{order_id}:refunded:{total}", order_id, "PartiallyRefunded", total)

    @staticmethod
    def _event(event_id: str, order_id: str, status: str, refunded: int = 0) -> PaymentEvent:
        return PaymentEvent(
            provider_event_id=event_id,
            provider_payment_id=order_id,
            status=status,
            refunded_amount=refunded,
            occurred_at=_now(),
        )

    def _run(self, payment: _Payment, call, *, config: dict | None = None):
        async def main():
            async with PayUProcessor(payment, config or self.config) as processor:
                return await call(processor)

        try:
            return asyncio.run(main())
        except InvalidCallbackError:
            raise
        except (GetPaidException, httpx.HTTPError) as exc:
            logger.exception("Błąd komunikacji z PayU")
            raise PaymentGatewayError("Operator płatności jest chwilowo niedostępny.") from exc
