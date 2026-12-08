"""Odpytanie operatora o płatności bez potwierdzenia (PULL), gdy webhook nie dochodzi.

Uruchamianie (np. z crona co kilka minut na serwerze demo)::

    python -m payments.sync

Zapytanie do operatora idzie **poza** transakcją, a każde zdarzenie jest
zapisywane we własnej, krótkiej transakcji, więc baza nie jest blokowana
na czas połączenia z operatorem. Zdarzenia mają deterministyczne id, więc
odpytanie i webhook z tą samą informacją nie podwajają wpłat (AC-025).
"""

import logging
import sys
from pathlib import Path
from collections.abc import Iterable, Mapping

from sqlalchemy import Engine

from operations.donation.ApplyPaymentStatusUpdateCommand import ApplyPaymentStatusUpdateCommand
from operations.donation.ListPendingDonationsQuery import ListPendingDonationsQuery
from operations.errors import BusinessRuleError, NotFoundError
from payments import PaymentEvent, PaymentGateway, PaymentGatewayError, get_gateway

logger = logging.getLogger(__name__)


def apply_events(engine: Engine, events: Iterable[PaymentEvent]) -> list[str]:
    """Zapisuje zdarzenia, każde w osobnej transakcji. Zwraca wyniki operacji."""
    results = []
    for event in events:
        with engine.connect() as connection:
            connection.info["begin_immediate"] = True
            with connection.begin():
                try:
                    results.append(
                        ApplyPaymentStatusUpdateCommand(connection).execute(**event.as_kwargs())
                    )
                except (BusinessRuleError, NotFoundError) as exc:
                    logger.warning("Pominięto zdarzenie %s: %s", event.provider_event_id, exc)
                    results.append("rejected")
    return results


def sync_payment(engine: Engine, gateway: PaymentGateway, provider_payment_id: str) -> list[str]:
    """Pobiera stan jednej płatności od operatora i zapisuje zdarzenia."""
    try:
        events = gateway.fetch_status(provider_payment_id)
    except PaymentGatewayError:
        logger.warning("Nie udało się pobrać statusu płatności %s", provider_payment_id)
        return []
    return apply_events(engine, events)


def sync_pending(engine: Engine, settings: Mapping | None = None, *, limit: int = 50) -> dict:
    gateway = get_gateway(settings)
    with engine.connect() as connection:
        with connection.begin():
            pending = ListPendingDonationsQuery(connection).execute(limit=limit)["items"]
    summary = {"checked": 0, "applied": 0}
    for donation in pending:
        results = sync_payment(engine, gateway, donation["provider_payment_id"])
        summary["checked"] += 1
        summary["applied"] += results.count("applied")
    return summary


def main() -> int:
    from dotenv import load_dotenv

    from database import create_engine_from_url

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    logging.basicConfig(level=logging.INFO)
    engine = create_engine_from_url()
    try:
        summary = sync_pending(engine)
    finally:
        engine.dispose()
    print(f"Sprawdzono płatności: {summary['checked']}, zmienione: {summary['applied']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
