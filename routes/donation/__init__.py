"""Trasy wsparcia finansowego (M8): wpłata, powrót od operatora, webhook,
historia, panel placówki, administracja i fałszywy operator.

Tu leżą helpery wspólne dla plików z tego katalogu.
"""

import logging
from decimal import Decimal, InvalidOperation

from flask import current_app, request, url_for

from operations.errors import BusinessRuleError
from payments import PaymentGateway, get_gateway, setting

logger = logging.getLogger(__name__)


def gateway() -> PaymentGateway:
    return get_gateway(current_app.config)


def parse_pln(value: str, label: str = "Kwota") -> int:
    """``"25"``, ``"25,50"``, ``"25.5"`` → grosze. Zły format → ``BusinessRuleError``."""
    value = value.strip().replace(" ", "").replace("zł", "").replace(",", ".")
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise BusinessRuleError(f"{label}: podaj kwotę w złotych, np. 25 albo 25,50.")
    if amount != amount.quantize(Decimal("0.01")) or amount <= 0:
        raise BusinessRuleError(f"{label}: podaj dodatnią kwotę z najwyżej dwoma miejscami po przecinku.")
    return int(amount * 100)


def parse_pln_list(value: str) -> str:
    """``"10; 25,50; 50"`` (zł) → ``"1000,2550,5000"`` (grosze, CSV dla operacji).

    Separatorem jest średnik (albo nowa linia), bo przecinek to część kwoty.
    """
    parts = [p for p in value.replace("\n", ";").split(";") if p.strip()]
    return ",".join(str(parse_pln(p, "Proponowane kwoty")) for p in parts)


def notify_url() -> str:
    """Adres webhooka dla operatora. Lokalnie: adres tunelu z ``PAYMENT_PUBLIC_URL``."""
    public = setting(current_app.config, "PAYMENT_PUBLIC_URL").rstrip("/")
    if public:
        return public + url_for("payments_webhook")
    return url_for("payments_webhook", _external=True)


def safe_local_url(url: str) -> str:
    """Adres przekierowania od bramki: względny (fałszywy operator) albo https operatora."""
    if url.startswith("/") and not url.startswith("//"):
        return url
    if url.startswith("https://"):
        return url
    raise BusinessRuleError("Operator płatności zwrócił niepoprawny adres.")


def customer_ip() -> str:
    return request.remote_addr or "127.0.0.1"
