"""Operator płatności (M8): wspólny interfejs dla fałszywego operatora i PayU.

Wybór backendu: ustawienie ``PAYMENT_BACKEND`` (``fake`` - domyślnie, albo
``payu``), z konfiguracji aplikacji lub ze zmiennej środowiskowej (``.env``).

Moduł nie zależy od Flaska: korzystają z niego trasy (``routes/donation/``)
i zadanie konsolowe ``python -m payments.sync``. Stan płatności zapisują
wyłącznie operacje z ``operations/donation/``; bramka tylko rozmawia
z operatorem i zamienia jego odpowiedzi na znormalizowane ``PaymentEvent``.
"""

import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Protocol

BACKENDS = ("fake", "payu")


class PaymentGatewayError(Exception):
    """Operator nie przyjął żądania albo nie odpowiedział."""


class InvalidWebhookError(Exception):
    """Powiadomienie bez poprawnego podpisu albo w nieznanym formacie."""


@dataclass(frozen=True)
class PaymentEvent:
    """Zdarzenie operatora w postaci argumentów ``ApplyPaymentStatusUpdateCommand``.

    ``refunded_amount`` to **skumulowana** suma zwrotów w groszach.
    ``provider_event_id`` musi być deterministyczny: ta sama informacja
    z webhooka i z odpytania API daje to samo id (deduplikacja, AC-025).
    """

    provider_event_id: str
    provider_payment_id: str
    status: str
    refunded_amount: int
    occurred_at: str

    def as_kwargs(self) -> dict:
        return asdict(self)


class PaymentGateway(Protocol):
    name: str

    def create_payment(
        self, *, donation_id: int, amount: int, description: str,
        return_url: str, notify_url: str, customer_ip: str,
    ) -> tuple[str, str]:
        """Rejestruje płatność. Zwraca ``(provider_payment_id, redirect_url)``."""

    def verify_webhook(self, body: bytes, headers: Mapping[str, str]) -> list[PaymentEvent]:
        """Sprawdza podpis i zwraca zdarzenia (lista może być pusta)."""

    def fetch_status(self, provider_payment_id: str) -> list[PaymentEvent]:
        """Aktualny stan płatności pobrany od operatora (PULL)."""

    def start_refund(self, provider_payment_id: str, amount: int) -> str | None:
        """Zleca zwrot ``amount`` groszy. Zwraca opcjonalny adres do przekierowania."""


def setting(settings: Mapping | None, name: str, default: str = "") -> str:
    """Wartość z konfiguracji aplikacji, a gdy jej brak - ze zmiennej środowiskowej."""
    if settings is not None and settings.get(name) not in (None, ""):
        return str(settings[name])
    return os.environ.get(name, default)


def backend_name(settings: Mapping | None = None) -> str:
    name = setting(settings, "PAYMENT_BACKEND", "fake").strip().lower()
    if name not in BACKENDS:
        raise RuntimeError(
            f"Nieznany PAYMENT_BACKEND={name!r}; dozwolone: {', '.join(BACKENDS)}"
        )
    return name


def get_gateway(settings: Mapping | None = None) -> PaymentGateway:
    """Bramka wybrana przez ``PAYMENT_BACKEND``."""
    if backend_name(settings) == "payu":
        from payments.payu import PayUGateway

        return PayUGateway.from_settings(settings)

    from payments.fake import FakeGateway

    return FakeGateway.from_settings(settings)
