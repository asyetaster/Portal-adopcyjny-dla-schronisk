"""Testy M8: wsparcie finansowe, fałszywy operator, webhook i adapter PayU."""

import hashlib
import json

import pytest

from operations.animal.AddAnimalPhotoCommand import AddAnimalPhotoCommand
from operations.animal.PublishAnimalProfileCommand import PublishAnimalProfileCommand
from operations.animal.WithdrawAnimalProfileCommand import WithdrawAnimalProfileCommand
from operations.donation.ApplyPaymentStatusUpdateCommand import ApplyPaymentStatusUpdateCommand
from operations.donation.ConfigureShelterDonationSettingsCommand import (
    ConfigureShelterDonationSettingsCommand,
)
from operations.donation.DisableShelterDonationsCommand import DisableShelterDonationsCommand
from operations.donation.EnableShelterDonationsCommand import EnableShelterDonationsCommand
from operations.donation.ExpireStalePendingDonationsCommand import (
    ExpireStalePendingDonationsCommand,
)
from operations.donation.GetAnimalDonationStatisticsQuery import GetAnimalDonationStatisticsQuery
from operations.donation.GetDonationOptionsQuery import GetDonationOptionsQuery
from operations.donation.GetShelterDonationStatisticsQuery import (
    GetShelterDonationStatisticsQuery,
)
from operations.donation.ListMyDonationsQuery import ListMyDonationsQuery
from operations.donation.ListShelterDonationsQuery import ListShelterDonationsQuery
from operations.donation.RequestDonationRefundCommand import RequestDonationRefundCommand
from operations.donation.SetAnimalDonationAvailabilityCommand import (
    SetAnimalDonationAvailabilityCommand,
)
from operations.donation.SetDonationProviderPaymentCommand import (
    SetDonationProviderPaymentCommand,
)
from operations.donation.SetShelterDonationStatisticsVisibilityCommand import (
    SetShelterDonationStatisticsVisibilityCommand,
)
from operations.donation.StartDonationCommand import StartDonationCommand
from operations.errors import BusinessRuleError, NotFoundError
from payments import InvalidWebhookError, PaymentEvent
from payments.fake import FakeGateway
from test_m3_animals import _animal, _login, _run, _shelter, _sql, _user

# --- Dane -------------------------------------------------------------------


def _configure(app, actor, sid, **overrides):
    params = dict(
        actor_id=actor, shelter_id=sid, recipient_name="Fundacja Łapa",
        provider_recipient_id="", suggested_amounts="2000,5000", min_amount=500,
        terms_text="Środki idą na opiekę nad zwierzętami.", support_contact="wplaty@example.com",
    )
    params.update(overrides)
    _run(app, ConfigureShelterDonationSettingsCommand, **params)


def _dog(app, actor, sid, name="Burek"):
    animal_id = _animal(app, actor, sid, name)
    _run(app, AddAnimalPhotoCommand, actor_id=actor, shelter_id=sid, animal_id=animal_id,
         file_path=f"uploads/animals/{name}.jpg", alt_text="Zdjęcie")
    _run(app, PublishAnimalProfileCommand, actor_id=actor, shelter_id=sid, animal_id=animal_id)
    return animal_id


@pytest.fixture()
def world(app):
    admin = _user(app, "admin@example.com", is_admin=True)
    manager = _user(app, "manager@example.com")
    donor = _user(app, "donor@example.com")
    donor2 = _user(app, "donor2@example.com")
    sid = _shelter(app, manager, "Schronisko A", approve_by=admin)
    _configure(app, manager, sid)
    _run(app, EnableShelterDonationsCommand, actor_id=admin, shelter_id=sid)
    dog = _dog(app, manager, sid)  # wsparcie włączone od publikacji
    return {"admin": admin, "manager": manager, "donor": donor, "donor2": donor2,
            "sid": sid, "dog": dog}


_payment_counter = iter(range(1, 10_000))


def _donation(app, world, amount=2000, *, user="donor", animal=False):
    donation_id = _run(app, StartDonationCommand, user_id=world[user], shelter_id=world["sid"],
                       amount=amount, animal_id=world["dog"] if animal else 0)
    ppid = f"fake-test-{next(_payment_counter)}"
    _run(app, SetDonationProviderPaymentCommand, donation_id=donation_id, provider_payment_id=ppid)
    return donation_id, ppid


def _apply(app, ppid, status, event_id=None, refunded=0):
    return _run(app, ApplyPaymentStatusUpdateCommand,
                provider_event_id=event_id or f"{ppid}:{status}:{refunded}",
                provider_payment_id=ppid, status=status, refunded_amount=refunded,
                occurred_at="2026-12-01T10:00:00Z")


def _donation_row(app, donation_id):
    return _sql(app, "SELECT * FROM donations WHERE id = :id", id=donation_id)[0]


def _stats(app, world):
    return _run(app, GetShelterDonationStatisticsQuery, shelter_id=world["sid"], public_only=False)


# --- Konfiguracja i aktywacja -----------------------------------------------

def test_settings_validation_and_terms_version(app, world):
    with pytest.raises(BusinessRuleError, match="minimalna"):
        _configure(app, world["manager"], world["sid"], min_amount=50)
    with pytest.raises(BusinessRuleError, match="poza limitami"):
        _configure(app, world["manager"], world["sid"], suggested_amounts="100")
    with pytest.raises(BusinessRuleError, match="maksymalna"):
        _configure(app, world["manager"], world["sid"], max_amount=100)

    _configure(app, world["manager"], world["sid"], suggested_amounts="5000,2000,2000")
    row = _sql(app, "SELECT * FROM donation_settings WHERE shelter_id = :id", id=world["sid"])[0]
    assert (row["suggested_amounts"], row["terms_version"]) == ("[2000, 5000]", 1)

    _configure(app, world["manager"], world["sid"], terms_text="Nowe zasady.")
    row = _sql(app, "SELECT * FROM donation_settings WHERE shelter_id = :id", id=world["sid"])[0]
    assert row["terms_version"] == 2
    assert row["enabled"] == 1  # edycja ustawień nie wyłącza wpłat


def test_enable_requires_approved_shelter_and_settings(app, world):
    pending = _shelter(app, world["manager"], "Schronisko B")  # Pending
    _configure(app, world["manager"], pending)
    with pytest.raises(BusinessRuleError, match="zatwierdzonej"):
        _run(app, EnableShelterDonationsCommand, actor_id=world["admin"], shelter_id=pending)

    other = _shelter(app, world["manager"], "Schronisko C", approve_by=world["admin"])
    with pytest.raises(NotFoundError):
        _run(app, EnableShelterDonationsCommand, actor_id=world["admin"], shelter_id=other)


def test_options_show_recipient_and_availability(app, world):  # AC-022, D13
    options = _run(app, GetDonationOptionsQuery, shelter_id=world["sid"], animal_id=world["dog"])
    assert options["available"] and options["recipient_name"] == "Fundacja Łapa"
    assert options["animal_name"] == "Burek" and options["suggested_amounts"] == [2000, 5000]

    _run(app, DisableShelterDonationsCommand, actor_id=world["manager"], shelter_id=world["sid"],
         reason="Przerwa")
    options = _run(app, GetDonationOptionsQuery, shelter_id=world["sid"])
    assert not options["available"]
    with pytest.raises(BusinessRuleError, match="nie przyjmuje"):
        _run(app, StartDonationCommand, user_id=world["donor"], shelter_id=world["sid"], amount=2000)


# --- Rozpoczęcie wpłaty -----------------------------------------------------

def test_start_donation_checks_limits_and_animal(app, world):
    start = dict(user_id=world["donor"], shelter_id=world["sid"])
    with pytest.raises(BusinessRuleError, match="Najmniejsza"):
        _run(app, StartDonationCommand, amount=100, **start)

    _configure(app, world["manager"], world["sid"], allow_custom_amount=False)
    with pytest.raises(BusinessRuleError, match="proponowanych"):
        _run(app, StartDonationCommand, amount=3000, **start)
    donation_id = _run(app, StartDonationCommand, amount=5000, animal_id=world["dog"], **start)
    row = _donation_row(app, donation_id)
    assert (row["status"], row["recipient_name"], row["animal_id"]) == (
        "Pending", "Fundacja Łapa", world["dog"])

    _run(app, WithdrawAnimalProfileCommand, actor_id=world["manager"], shelter_id=world["sid"],
         animal_id=world["dog"], reason="Test")
    with pytest.raises(BusinessRuleError, match="zwierzęcia"):
        _run(app, StartDonationCommand, amount=5000, animal_id=world["dog"], **start)


def test_published_animal_has_donations_on_and_manager_can_turn_off(app, client, world):
    assert _sql(app, "SELECT donations_enabled FROM animals WHERE id = :id",
                id=world["dog"])[0]["donations_enabled"] == 1

    _login(client, "manager@example.com")
    client.post(f"/panel/shelters/{world['sid']}/animals/{world['dog']}/donations",
                data={"enabled": "0"})
    assert _sql(app, "SELECT donations_enabled FROM animals WHERE id = :id",
                id=world["dog"])[0]["donations_enabled"] == 0
    with pytest.raises(BusinessRuleError, match="zwierzęcia"):
        _run(app, StartDonationCommand, user_id=world["donor"], shelter_id=world["sid"],
             amount=2000, animal_id=world["dog"])
    # Wsparcie ogólne placówki działa dalej.
    _run(app, StartDonationCommand, user_id=world["donor"], shelter_id=world["sid"], amount=2000)

    _login(client, "donor@example.com")
    assert "Nakarm psiaka" not in client.get(f"/animals/{world['dog']}").get_data(as_text=True)


def test_only_manager_toggles_animal_donations(app, client, world):
    employee = _user(app, "employee@example.com")
    _sql(app, """INSERT INTO shelter_employees (shelter_id, user_id, is_manager, assigned_by)
                 VALUES (:s, :u, 0, :m)""", s=world["sid"], u=employee, m=world["manager"])
    _login(client, "employee@example.com")
    response = client.post(f"/panel/shelters/{world['sid']}/animals/{world['dog']}/donations",
                           data={"enabled": "0"})
    assert response.status_code == 403


def test_no_donate_button_when_shelter_donations_off(app, client, world):
    _run(app, DisableShelterDonationsCommand, actor_id=world["manager"], shelter_id=world["sid"],
         reason="Przerwa")
    _login(client, "donor@example.com")
    assert "Nakarm psiaka" not in client.get(f"/animals/{world['dog']}").get_data(as_text=True)


def test_cannot_enable_donations_for_draft(app, world):
    draft = _animal(app, world["manager"], world["sid"], "Szkic")
    with pytest.raises(BusinessRuleError, match="opublikowanej"):
        _run(app, SetAnimalDonationAvailabilityCommand, actor_id=world["manager"],
             shelter_id=world["sid"], animal_id=draft, enabled=True)


# --- Statusy z operatora ----------------------------------------------------

def test_duplicate_event_does_not_double_count(app, world):  # AC-025
    _, ppid = _donation(app, world)
    assert _apply(app, ppid, "Succeeded", event_id="evt-1") == "applied"
    assert _apply(app, ppid, "Succeeded", event_id="evt-1") == "duplicate"
    assert _apply(app, ppid, "Succeeded", event_id="evt-2") == "ignored"
    assert _stats(app, world) == {"total": 2000, "donations_count": 1, "supporters_count": 1}
    assert _sql(app, "SELECT COUNT(*) AS n FROM payment_events")[0]["n"] == 2


def test_late_events_do_not_move_status_back(app, world):
    _, ppid = _donation(app, world)
    _apply(app, ppid, "Succeeded")
    assert _apply(app, ppid, "Failed") == "ignored"
    assert _apply(app, ppid, "Pending") == "ignored"
    row = _sql(app, "SELECT status, confirmed_at FROM donations WHERE provider_payment_id = :p", p=ppid)[0]
    assert (row["status"], row["confirmed_at"]) == ("Succeeded", "2026-12-01T10:00:00Z")


def test_succeeded_after_local_expiry_is_accepted(app, world):
    donation_id, ppid = _donation(app, world)
    _sql(app, "UPDATE donations SET created_at = '2020-01-01T00:00:00Z' WHERE id = :id", id=donation_id)
    assert _run(app, ExpireStalePendingDonationsCommand, older_than_hours=24) == 1
    assert _donation_row(app, donation_id)["status"] == "Cancelled"
    assert _apply(app, ppid, "Succeeded") == "applied"  # pieniądze wpłynęły do operatora
    assert _donation_row(app, donation_id)["status"] == "Succeeded"


def test_refunds_and_statistics(app, world):  # AC-027, AC-028, BR-059
    _, ppid1 = _donation(app, world, 2000, animal=True)
    _, ppid2 = _donation(app, world, 5000)
    _, ppid3 = _donation(app, world, 3000, user="donor2")
    _, ppid4 = _donation(app, world, 1000, user="donor2")  # nieopłacona
    for ppid in (ppid1, ppid2, ppid3):
        _apply(app, ppid, "Succeeded")
    _apply(app, ppid4, "Failed")

    # Zwrot przed potwierdzeniem jest pomijany, kwoty zwrotów są skumulowane.
    assert _apply(app, ppid1, "PartiallyRefunded", refunded=500) == "applied"
    assert _apply(app, ppid1, "PartiallyRefunded", refunded=300) == "ignored"  # nie cofa
    _apply(app, ppid3, "PartiallyRefunded", refunded=3000)  # status ustala kwota → Refunded
    row = _sql(app, "SELECT status, refunded_amount FROM donations WHERE provider_payment_id = :p", p=ppid3)[0]
    assert (row["status"], row["refunded_amount"]) == ("Refunded", 3000)
    with pytest.raises(BusinessRuleError):
        _apply(app, ppid2, "PartiallyRefunded", refunded=9999)

    # Całkowicie zwrócona nie liczy się wcale, donor2 nie jest wspierającym.
    assert _stats(app, world) == {"total": 1500 + 5000, "donations_count": 2, "supporters_count": 1}
    animal_stats = _run(app, GetAnimalDonationStatisticsQuery, animal_id=world["dog"], public_only=False)
    assert animal_stats == {"total": 1500, "donations_count": 1, "supporters_count": 1}


def test_public_statistics_only_when_enabled(app, world):
    assert _run(app, GetShelterDonationStatisticsQuery, shelter_id=world["sid"]) is None
    _run(app, SetShelterDonationStatisticsVisibilityCommand, actor_id=world["manager"],
         shelter_id=world["sid"], public=True)
    assert _run(app, GetShelterDonationStatisticsQuery, shelter_id=world["sid"])["total"] == 0


def test_donation_does_not_change_adoption_status(app, world):  # AC-042
    _, ppid = _donation(app, world, animal=True)
    _apply(app, ppid, "Succeeded")
    animal = _sql(app, "SELECT status FROM animals WHERE id = :id", id=world["dog"])[0]
    assert animal["status"] == "Available"
    assert _sql(app, "SELECT COUNT(*) AS n FROM adoption_applications")[0]["n"] == 0


def test_lists_are_scoped(app, world):  # BR-057, BR-058
    _donation(app, world)
    _donation(app, world, user="donor2")
    mine = _run(app, ListMyDonationsQuery, user_id=world["donor"])
    assert mine["pagination"]["total"] == 1
    other = _shelter(app, world["manager"], "Inna", approve_by=world["admin"])
    assert _run(app, ListShelterDonationsQuery, shelter_id=other)["pagination"]["total"] == 0
    panel = _run(app, ListShelterDonationsQuery, shelter_id=world["sid"])
    assert panel["pagination"]["total"] == 2
    assert "user_id" not in panel["items"][0]


def test_refund_request_rules(app, world):
    donation_id, ppid = _donation(app, world, 2000)
    refund = dict(actor_id=world["admin"], donation_id=donation_id)
    with pytest.raises(BusinessRuleError, match="potwierdzoną"):
        _run(app, RequestDonationRefundCommand, amount=100, **refund)
    _apply(app, ppid, "Succeeded")
    _apply(app, ppid, "PartiallyRefunded", refunded=1500)
    with pytest.raises(BusinessRuleError, match="5,00 zł"):
        _run(app, RequestDonationRefundCommand, amount=501, **refund)
    with pytest.raises(BusinessRuleError, match="administrator"):
        _run(app, RequestDonationRefundCommand, actor_id=world["donor"], donation_id=donation_id,
             amount=100)
    assert _run(app, RequestDonationRefundCommand, amount=500, **refund) == ppid
    assert _donation_row(app, donation_id)["refunded_amount"] == 1500  # zlecenie nic nie zmienia


# --- Przez przeglądarkę: fałszywy operator i webhook --------------------------

def test_full_flow_with_fake_operator(app, client, world):  # AC-021, AC-024, AC-026
    _login(client, "donor@example.com")
    page = client.get(f"/animals/{world['dog']}")
    assert "Nakarm psiaka" in page.get_data(as_text=True)

    form = client.get(f"/donate?shelter_id={world['sid']}&animal_id={world['dog']}")
    assert "Fundacja Łapa" in form.get_data(as_text=True)

    response = client.post("/donate", data={
        "shelter_id": world["sid"], "animal_id": world["dog"], "amount": "custom",
        "custom_amount": "12,50", "accept_terms": "1",
    })
    assert response.status_code == 303
    assert response.location.startswith("/fake-operator/pay/fake-")
    donation = _sql(app, "SELECT * FROM donations")[0]
    assert (donation["amount"], donation["status"]) == (1250, "Pending")

    # Powrót bez potwierdzenia operatora nie zmienia statusu (AC-024).
    page = client.get(f"/donations/{donation['id']}/return")
    assert "Czekamy na potwierdzenie" in page.get_data(as_text=True)

    client.post(response.location, data={"action": "pay"})
    assert _donation_row(app, donation["id"])["status"] == "Succeeded"
    client.post(response.location, data={"action": "resend"})  # to samo zdarzenie ponownie
    assert _sql(app, "SELECT COUNT(*) AS n FROM payment_events")[0]["n"] == 1

    history = client.get("/account/donations").get_data(as_text=True)
    assert "12,50 zł" in history and "Opłacona" in history


def test_donate_requires_terms_and_valid_amount(app, client, world):
    _login(client, "donor@example.com")
    base = {"shelter_id": world["sid"], "amount": "20.00"}
    client.post("/donate", data=base)
    client.post("/donate", data={**base, "amount": "abc", "accept_terms": "1"})
    assert _sql(app, "SELECT COUNT(*) AS n FROM donations")[0]["n"] == 0


def test_webhook_checks_signature(app, client, world):
    _, ppid = _donation(app, world)
    fake = FakeGateway(secret_key="test-secret")
    body, headers = fake.build_notification(PaymentEvent(
        provider_event_id="evt-x", provider_payment_id=ppid, status="Succeeded",
        refunded_amount=0, occurred_at="2026-12-01T10:00:00Z"))

    bad = client.post("/payments/webhook", data=body, headers={**headers, "X-Fake-Operator-Signature": "00"})
    assert bad.status_code == 400
    assert _sql(app, "SELECT status FROM donations")[0]["status"] == "Pending"

    for _ in range(2):  # drugie wysłanie = duplikat
        ok = client.post("/payments/webhook", data=body, headers=headers)
        assert ok.status_code == 200
    assert _stats(app, world)["donations_count"] == 1

    unknown, unknown_headers = fake.build_notification(PaymentEvent(
        provider_event_id="evt-y", provider_payment_id="nie-ma", status="Succeeded",
        refunded_amount=0, occurred_at=""))
    assert client.post("/payments/webhook", data=unknown, headers=unknown_headers).status_code == 200


def test_admin_refund_goes_through_operator(app, client, world):
    donation_id, ppid = _donation(app, world, 2000)
    _apply(app, ppid, "Succeeded")
    _login(client, "admin@example.com")
    response = client.post(f"/admin/donations/{donation_id}/refund", data={"amount": "5"})
    assert response.status_code == 303
    assert response.location == f"/fake-operator/pay/{ppid}?refund=500"
    assert _donation_row(app, donation_id)["status"] == "Succeeded"  # czeka na operatora

    client.post(f"/fake-operator/pay/{ppid}", data={"action": "refund_amount", "refund_amount": "500"})
    row = _donation_row(app, donation_id)
    assert (row["status"], row["refunded_amount"]) == ("PartiallyRefunded", 500)
    assert "Zdarzenia operatora" in client.get(f"/admin/donations/{donation_id}").get_data(as_text=True)


def test_panel_and_admin_pages_render(app, client, world):
    _donation(app, world)
    _login(client, "manager@example.com")
    for url in (f"/panel/shelters/{world['sid']}/donations",
                f"/panel/shelters/{world['sid']}/donations/settings",
                f"/panel/shelters/{world['sid']}/animals/{world['dog']}"):
        assert client.get(url).status_code == 200, url
    client.post(f"/panel/shelters/{world['sid']}/donations/settings", data={
        "recipient_name": "Fundacja Łapa", "min_amount": "5", "suggested_amounts": "10; 25,50",
        "allow_custom_amount": "1", "terms_text": "Zasady", "support_contact": "x@example.com",
    })
    row = _sql(app, "SELECT suggested_amounts FROM donation_settings")[0]
    assert row["suggested_amounts"] == "[1000, 2550]"

    _login(client, "admin@example.com")
    for url in ("/admin/donations", "/admin/donations/activations", "/admin/donations/1"):
        assert client.get(url).status_code == 200, url


def test_other_user_cannot_see_donation(app, client, world):
    donation_id, ppid = _donation(app, world)
    _login(client, "donor2@example.com")
    assert client.get(f"/account/donations/{donation_id}").status_code == 404
    assert client.get(f"/fake-operator/pay/{ppid}").status_code == 404


# --- Adapter PayU (bez sieci) -------------------------------------------------

SECOND_KEY = "b6ca15b0d1020e8094d9b5f8d163db54"


@pytest.fixture()
def payu():
    from payments.payu import PayUGateway

    return PayUGateway.from_settings({
        "PAYU_POS_ID": "300746", "PAYU_SECOND_KEY": SECOND_KEY,
        "PAYU_OAUTH_ID": "300746", "PAYU_OAUTH_SECRET": "secret",
    })


def _payu_notification(status, order_id="ORDER1"):
    body = json.dumps({"order": {
        "orderId": order_id, "extOrderId": "lwl-1-abc", "currencyCode": "PLN",
        "totalAmount": "2000", "status": status,
    }}).encode()
    signature = hashlib.sha256(body + SECOND_KEY.encode()).hexdigest()
    return body, {"OpenPayu-Signature": f"sender=checkout;signature={signature};algorithm=SHA-256"}


def test_payu_webhook_maps_status_and_checks_signature(payu):
    body, headers = _payu_notification("COMPLETED")
    [event] = payu.verify_webhook(body, headers)
    assert (event.provider_event_id, event.provider_payment_id, event.status) == (
        "payu:ORDER1:COMPLETED", "ORDER1", "Succeeded")

    body, headers = _payu_notification("CANCELED")
    assert payu.verify_webhook(body, headers)[0].status == "Cancelled"
    body, headers = _payu_notification("PENDING")
    assert payu.verify_webhook(body, headers) == []

    with pytest.raises(InvalidWebhookError):
        payu.verify_webhook(body, {"OpenPayu-Signature": "signature=00;algorithm=SHA-256"})


def test_payu_poll_uses_same_event_id_as_webhook(payu, monkeypatch):
    from getpaid_core.enums import PaymentEvent as CoreEvent
    from getpaid_core.types import PaymentUpdate
    from getpaid_payu.processor import PayUProcessor

    async def fake_fetch(self, **kwargs):
        return PaymentUpdate(payment_event=CoreEvent.PAYMENT_CAPTURED, external_id="ORDER1")

    monkeypatch.setattr(PayUProcessor, "fetch_payment_status", fake_fetch)
    monkeypatch.setattr(type(payu), "_refund_event", lambda self, order_id: None)
    [polled] = payu.fetch_status("ORDER1")
    body, headers = _payu_notification("COMPLETED")
    [pushed] = payu.verify_webhook(body, headers)
    assert polled.provider_event_id == pushed.provider_event_id


def test_payu_refund_sum_is_cumulative(payu, monkeypatch):
    from decimal import Decimal

    from getpaid_payu.client import PayUClient

    async def fake_refunds(self, order_id):
        return {"refunds": [
            {"refundId": "R1", "amount": Decimal("5.00"), "status": "FINALIZED"},
            {"refundId": "R2", "amount": Decimal("2.50"), "status": "FINALIZED"},
            {"refundId": "R3", "amount": Decimal("9.00"), "status": "PENDING"},
        ]}

    monkeypatch.setattr(PayUClient, "get_refunds", fake_refunds)
    event = payu._refund_event("ORDER1")
    assert (event.refunded_amount, event.provider_event_id) == (750, "payu:ORDER1:refunded:750")


def test_payu_requires_credentials():
    from payments.payu import PayUGateway

    with pytest.raises(RuntimeError, match="PAYU_POS_ID"):
        PayUGateway.from_settings({"PAYU_POS_ID": ""})
