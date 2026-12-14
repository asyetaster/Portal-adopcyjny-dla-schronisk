"""Testy M6: wolontariat (oferta, nabór, zgłoszenia, obsługa, widoki)."""

import pytest
from sqlalchemy import text

from mailer import list_mails, read_mail
from operations.errors import BusinessRuleError, NotFoundError
from operations.shelter.ApproveShelterRegistrationCommand import ApproveShelterRegistrationCommand
from operations.shelter.AssignShelterEmployeeCommand import AssignShelterEmployeeCommand
from operations.shelter.BlockShelterCommand import BlockShelterCommand
from operations.shelter.SubmitShelterRegistrationCommand import SubmitShelterRegistrationCommand
from operations.user.BlockUserCommand import BlockUserCommand
from operations.user.CreateUserCommand import CreateUserCommand
from operations.volunteering.AcceptVolunteerApplicationCommand import AcceptVolunteerApplicationCommand
from operations.volunteering.CloseVolunteerRecruitmentCommand import CloseVolunteerRecruitmentCommand
from operations.volunteering.EndVolunteerCooperationCommand import EndVolunteerCooperationCommand
from operations.volunteering.GetShelterVolunteeringOfferQuery import GetShelterVolunteeringOfferQuery
from operations.volunteering.GetVolunteerApplicationQuery import GetVolunteerApplicationQuery
from operations.volunteering.ListMyVolunteerApplicationsQuery import ListMyVolunteerApplicationsQuery
from operations.volunteering.ListShelterVolunteerApplicationsQuery import (
    ListShelterVolunteerApplicationsQuery,
)
from operations.volunteering.OpenVolunteerRecruitmentCommand import OpenVolunteerRecruitmentCommand
from operations.volunteering.RejectVolunteerApplicationCommand import RejectVolunteerApplicationCommand
from operations.volunteering.SendVolunteerApplicationMessageCommand import (
    SendVolunteerApplicationMessageCommand,
)
from operations.volunteering.StartVolunteerApplicationReviewCommand import (
    StartVolunteerApplicationReviewCommand,
)
from operations.volunteering.SubmitVolunteerApplicationCommand import SubmitVolunteerApplicationCommand
from operations.volunteering.UpdateShelterVolunteeringOfferCommand import (
    UpdateShelterVolunteeringOfferCommand,
)
from operations.volunteering.WithdrawVolunteerApplicationCommand import (
    WithdrawVolunteerApplicationCommand,
)


def _run(app, cls, **kwargs):
    """Jedna transakcja na wywołanie, jak w runnerze test.py."""
    with app.app_context():
        with app.extensions["db_engine"].connect() as conn:
            trans = conn.begin()
            try:
                result = cls(conn).execute(**kwargs)
            except BaseException:
                trans.rollback()
                raise
            trans.commit()
    return result


def _mails(app):
    with app.app_context():
        return [read_mail(m["name"]) for m in list_mails()]


def _sql(app, sql, **params):
    with app.app_context():
        with app.extensions["db_engine"].connect() as conn:
            return conn.execute(text(sql), params).mappings().all()


def _user(app, email, *, is_admin=False):
    return _run(
        app, CreateUserCommand, email=email, password="demo1234",
        first_name="Jan", last_name=email.split("@")[0], is_admin=is_admin,
    )


def _shelter(app, owner, admin, name="Schronisko Testowe", *, approve=True):
    sid = _run(
        app, SubmitShelterRegistrationCommand, actor_id=owner, name=name,
        street_address="ul. Testowa 1", postal_code="00-001", city="Warszawa",
        voivodeship="mazowieckie", contact_email="kontakt@example.com",
    )
    if approve:
        _run(app, ApproveShelterRegistrationCommand, actor_id=admin, shelter_id=sid)
    return sid


OFFER = dict(
    description="Pomagaj z nami.", forms_of_help="spacery, karmienie, spacery",
    requirements="Regulamin\nWdrożenie", age_rules="Pełnoletni",
    onboarding_info="Wdrożenie w sobotę", contact_info="kontakt@example.com",
)


def _offer(app, owner, sid, *, open_=True):
    _run(app, UpdateShelterVolunteeringOfferCommand, actor_id=owner, shelter_id=sid, **OFFER)
    if open_:
        _run(app, OpenVolunteerRecruitmentCommand, actor_id=owner, shelter_id=sid)


def _apply(app, user, sid, **over):
    args = dict(
        user_id=user, shelter_id=sid, availability="soboty", contact_name="Ola Test",
        contact_email="ola@example.com", rules_accepted=True, age_confirmed=True,
        preferred_forms="spacery",
    )
    args.update(over)
    return _run(app, SubmitVolunteerApplicationCommand, **args)


@pytest.fixture()
def world(app):
    admin = _user(app, "admin@example.com", is_admin=True)
    owner = _user(app, "owner@example.com")
    volunteer = _user(app, "ola@example.com")
    sid = _shelter(app, owner, admin)
    return dict(admin=admin, owner=owner, volunteer=volunteer, sid=sid)


# ---------- oferta i nabór ----------

def test_offer_upsert_keeps_recruitment_state(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    offer = _run(app, GetShelterVolunteeringOfferQuery, shelter_id=w["sid"])
    assert offer["forms"] == ["spacery", "karmienie"]          # bez duplikatu
    assert offer["recruitment_open"] == 1
    assert offer["requirement_lines"] == ["Regulamin", "Wdrożenie"]

    _run(app, UpdateShelterVolunteeringOfferCommand, actor_id=w["owner"], shelter_id=w["sid"],
         **{**OFFER, "description": "Nowy opis"})
    offer = _run(app, GetShelterVolunteeringOfferQuery, shelter_id=w["sid"])
    assert offer["description"] == "Nowy opis"
    assert offer["recruitment_open"] == 1                       # zapis oferty nie zmienia naboru


def test_offer_requires_description(app, world):
    with pytest.raises(BusinessRuleError):
        _run(app, UpdateShelterVolunteeringOfferCommand, actor_id=world["owner"],
             shelter_id=world["sid"], **{**OFFER, "description": "  "})


def test_open_needs_offer_and_approved_shelter(app, world):
    w = world
    with pytest.raises(BusinessRuleError, match="ofertę"):
        _run(app, OpenVolunteerRecruitmentCommand, actor_id=w["owner"], shelter_id=w["sid"])

    pending = _shelter(app, w["owner"], w["admin"], "Oczekująca", approve=False)
    _run(app, UpdateShelterVolunteeringOfferCommand, actor_id=w["owner"], shelter_id=pending, **OFFER)
    with pytest.raises(BusinessRuleError, match="zatwierdzeniu"):          # RB-001
        _run(app, OpenVolunteerRecruitmentCommand, actor_id=w["owner"], shelter_id=pending)


def test_open_close_cycle(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    with pytest.raises(BusinessRuleError, match="już otwarty"):
        _run(app, OpenVolunteerRecruitmentCommand, actor_id=w["owner"], shelter_id=w["sid"])
    _run(app, CloseVolunteerRecruitmentCommand, actor_id=w["owner"], shelter_id=w["sid"], reason="Komplet")
    assert _run(app, GetShelterVolunteeringOfferQuery, shelter_id=w["sid"])["recruitment_open"] == 0
    with pytest.raises(BusinessRuleError, match="już zamknięty"):
        _run(app, CloseVolunteerRecruitmentCommand, actor_id=w["owner"], shelter_id=w["sid"])


def test_blocked_shelter_is_read_only(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    _run(app, BlockShelterCommand, actor_id=w["admin"], shelter_id=w["sid"], reason="Test")
    for cls, kwargs in (
        (UpdateShelterVolunteeringOfferCommand, OFFER),
        (CloseVolunteerRecruitmentCommand, {}),
        (OpenVolunteerRecruitmentCommand, {}),
    ):
        with pytest.raises(BusinessRuleError, match="zablokowana"):
            _run(app, cls, actor_id=w["owner"], shelter_id=w["sid"], **kwargs)
    with pytest.raises(BusinessRuleError):                                   # nabór nie przyjmuje zgłoszeń
        _apply(app, w["volunteer"], w["sid"])


# ---------- zgłoszenie ----------

def test_submit_without_adoption_profile_ac029(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    assert _sql(app, "SELECT COUNT(*) AS n FROM adoption_profiles")[0]["n"] == 0
    application_id = _apply(app, w["volunteer"], w["sid"])
    application = _run(app, GetVolunteerApplicationQuery, application_id=application_id,
                       user_id=w["volunteer"])
    assert application["status"] == "Submitted"
    assert application["forms"] == ["spacery"]
    assert [e["to_status"] for e in application["events"]] == ["Submitted"]


def test_submit_sends_mail_to_shelter_ac030(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    _apply(app, w["volunteer"], w["sid"])
    mails = _mails(app)
    assert any("Nowe zgłoszenie wolontariackie" in m["subject"] for m in mails)
    assert "Ola Test" in mails[0]["body"]


def test_submit_requires_open_recruitment(app, world):
    w = world
    with pytest.raises(BusinessRuleError, match="nie przyjmuje"):
        _apply(app, w["volunteer"], w["sid"])                                # brak oferty
    _offer(app, w["owner"], w["sid"], open_=False)
    with pytest.raises(BusinessRuleError, match="zamknięty"):
        _apply(app, w["volunteer"], w["sid"])


def test_submit_requires_declarations_and_data(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    with pytest.raises(BusinessRuleError, match="zasadami"):
        _apply(app, w["volunteer"], w["sid"], rules_accepted=False)
    with pytest.raises(BusinessRuleError, match="wieku"):
        _apply(app, w["volunteer"], w["sid"], age_confirmed=False)
    with pytest.raises(BusinessRuleError, match="dostępność"):
        _apply(app, w["volunteer"], w["sid"], availability=" ")
    with pytest.raises(BusinessRuleError, match="e-mail"):
        _apply(app, w["volunteer"], w["sid"], contact_email="nie-mail")
    with pytest.raises(BusinessRuleError, match="z oferty"):
        _apply(app, w["volunteer"], w["sid"], preferred_forms="latanie")


def test_one_active_application_ac032(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    first = _apply(app, w["volunteer"], w["sid"])
    with pytest.raises(BusinessRuleError, match="aktywne zgłoszenie"):
        _apply(app, w["volunteer"], w["sid"])
    # po wycofaniu można wysłać nowe (BR-065)
    _run(app, WithdrawVolunteerApplicationCommand, user_id=w["volunteer"], application_id=first)
    second = _apply(app, w["volunteer"], w["sid"])
    assert second != first


# ---------- obsługa ----------

def test_full_handling_ac031(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    ctx = dict(actor_id=w["owner"], shelter_id=w["sid"], application_id=aid)

    _run(app, StartVolunteerApplicationReviewCommand, message="Zadzwonimy", **ctx)
    _run(app, SendVolunteerApplicationMessageCommand, message="Wtorek 10:00?", **ctx)
    _run(app, AcceptVolunteerApplicationCommand, instructions="Przyjdź w sobotę o 9:00", **ctx)

    application = _run(app, GetVolunteerApplicationQuery, application_id=aid, shelter_id=w["sid"])
    assert application["status"] == "Accepted"
    assert application["instructions"] == "Przyjdź w sobotę o 9:00"
    assert application["closed_at"] is None
    assert [e["type"] for e in application["events"]] == [
        "StatusChange", "StatusChange", "Message", "StatusChange"]
    assert all(e["author_id"] for e in application["events"])               # BR-064: autor i data
    accepted = [m for m in _mails(app) if "zaakceptowane" in m["subject"]]
    assert accepted and accepted[0]["to"] == "ola@example.com"               # mail do osoby
    assert "Przyjdź w sobotę o 9:00" in accepted[0]["body"]

    _run(app, EndVolunteerCooperationCommand, reason="Koniec sezonu", **ctx)
    ended = _run(app, GetVolunteerApplicationQuery, application_id=aid, shelter_id=w["sid"])
    assert ended["status"] == "Ended" and ended["closed_at"] is not None and not ended["is_active"]
    with pytest.raises(BusinessRuleError, match="aktywnego"):
        _run(app, SendVolunteerApplicationMessageCommand, message="Hej", **ctx)


def test_reject_needs_reason_and_closes(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    ctx = dict(actor_id=w["owner"], shelter_id=w["sid"], application_id=aid)
    with pytest.raises(BusinessRuleError, match="Powód"):
        _run(app, RejectVolunteerApplicationCommand, reason=" ", **ctx)
    _run(app, RejectVolunteerApplicationCommand, reason="Brak miejsc", **ctx)
    application = _run(app, GetVolunteerApplicationQuery, application_id=aid, user_id=w["volunteer"])
    assert application["status"] == "Rejected" and application["closed_at"]
    assert application["events"][-1]["message"] == "Brak miejsc"
    with pytest.raises(BusinessRuleError):                                   # odrzuconego nie akceptujemy
        _run(app, AcceptVolunteerApplicationCommand, instructions="x", **ctx)
    _apply(app, w["volunteer"], w["sid"])                                    # nowe zgłoszenie po odrzuceniu


def test_invalid_transitions(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    ctx = dict(actor_id=w["owner"], shelter_id=w["sid"], application_id=aid)
    with pytest.raises(BusinessRuleError):                                   # End tylko z Accepted
        _run(app, EndVolunteerCooperationCommand, reason="x", **ctx)
    _run(app, StartVolunteerApplicationReviewCommand, **ctx)
    with pytest.raises(BusinessRuleError):                                   # drugi raz nie
        _run(app, StartVolunteerApplicationReviewCommand, **ctx)
    with pytest.raises(BusinessRuleError, match="Instrukcje"):
        _run(app, AcceptVolunteerApplicationCommand, instructions=" ", **ctx)


def test_shelter_scope_ac005(app, world):
    """Pracownik innej placówki nie obsłuży cudzego zgłoszenia (BR-049)."""
    w = world
    other = _shelter(app, w["owner"], w["admin"], "Inna placówka")
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    with pytest.raises(NotFoundError):
        _run(app, AcceptVolunteerApplicationCommand, actor_id=w["owner"], shelter_id=other,
             application_id=aid, instructions="x")
    assert _run(app, GetVolunteerApplicationQuery, application_id=aid, shelter_id=other) is None
    assert _run(app, GetVolunteerApplicationQuery, application_id=aid, user_id=w["owner"]) is None


def test_withdraw_only_own_and_active(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    with pytest.raises(NotFoundError):
        _run(app, WithdrawVolunteerApplicationCommand, user_id=w["owner"], application_id=aid)
    _run(app, WithdrawVolunteerApplicationCommand, user_id=w["volunteer"], application_id=aid, reason="Plany")
    with pytest.raises(BusinessRuleError, match="aktywne"):
        _run(app, WithdrawVolunteerApplicationCommand, user_id=w["volunteer"], application_id=aid)


def test_lists_scope_and_filter(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    mine = _run(app, ListMyVolunteerApplicationsQuery, user_id=w["volunteer"])
    assert [a["id"] for a in mine["items"]] == [aid]
    assert _run(app, ListMyVolunteerApplicationsQuery, user_id=w["owner"])["items"] == []
    assert _run(app, ListMyVolunteerApplicationsQuery, user_id=w["volunteer"], status="Accepted")["items"] == []
    shelter = _run(app, ListShelterVolunteerApplicationsQuery, shelter_id=w["sid"])
    assert shelter["new_count"] == 1 and shelter["items"][0]["contact_name"] == "Ola Test"
    other = _shelter(app, w["owner"], w["admin"], "Inna")
    assert _run(app, ListShelterVolunteerApplicationsQuery, shelter_id=other)["items"] == []


def test_blocking_user_closes_active_applications_r4(app, world):
    w = world
    _offer(app, w["owner"], w["sid"])
    aid = _apply(app, w["volunteer"], w["sid"])
    _run(app, BlockUserCommand, actor_id=w["admin"], user_id=w["volunteer"], reason="Spam")
    application = _run(app, GetVolunteerApplicationQuery, application_id=aid)
    assert application["status"] == "Withdrawn" and application["closed_at"]
    assert "zablokowaniem" in application["events"][-1]["message"]


# ---------- widoki ----------

def _login(client, email):
    client.post("/login", data={"email": email, "password": "demo1234"})


def test_views_end_to_end(app, client, world):
    w = world
    _offer(app, w["owner"], w["sid"])

    # strona publiczna: oferta i sekcja na profilu placówki
    page = client.get(f"/shelters/{w['sid']}/volunteering")
    assert page.status_code == 200 and "Nabór otwarty" in page.get_data(as_text=True)
    assert "Zobacz ofertę wolontariatu" in client.get(f"/shelters/{w['sid']}").get_data(as_text=True)

    # zgłoszenie wymaga logowania
    assert client.get(f"/shelters/{w['sid']}/volunteering/apply").status_code == 302
    _login(client, "ola@example.com")
    form = client.get(f"/shelters/{w['sid']}/volunteering/apply")
    assert form.status_code == 200 and "Wymagania placówki" in form.get_data(as_text=True)
    response = client.post(
        f"/shelters/{w['sid']}/volunteering/apply",
        data={"contact_name": "Ola Test", "contact_email": "ola@example.com", "availability": "soboty",
              "preferred_forms": "spacery", "rules_accepted": "1", "age_confirmed": "1"},
    )
    assert response.status_code == 303
    location = response.headers["Location"]
    detail = client.get(location)
    assert detail.status_code == 200 and "Złożone" in detail.get_data(as_text=True)
    assert "Mój wolontariat" in client.get("/account/volunteering").get_data(as_text=True)

    # drugie zgłoszenie jest odrzucone komunikatem, nie błędem 500
    again = client.post(f"/shelters/{w['sid']}/volunteering/apply",
                        data={"contact_name": "O", "contact_email": "o@example.com", "availability": "x",
                              "rules_accepted": "1", "age_confirmed": "1"}, follow_redirects=True)
    assert again.status_code == 200

    # obca osoba nie widzi zgłoszenia (404), a pracownik cudzej placówki nie ma panelu (403)
    client.post("/logout")
    _login(client, "owner@example.com")
    assert client.get(location).status_code == 404
    aid = location.rsplit("/", 1)[1]
    panel = f"/panel/shelters/{w['sid']}/volunteering/applications"
    assert "Ola Test" in client.get(panel).get_data(as_text=True)
    for action, data in (("review", {"message": "Hej"}), ("accept", {"instructions": "Sobota 9:00"})):
        assert client.post(f"{panel}/{aid}/{action}", data=data).status_code == 303
    assert "Sobota 9:00" in client.get(f"{panel}/{aid}").get_data(as_text=True)
    assert client.get(f"/panel/shelters/{w['sid']}").status_code == 200   # pulpit z licznikiem

    client.post("/logout")
    _login(client, "ola@example.com")
    assert "Sobota 9:00" in client.get(location).get_data(as_text=True)    # instrukcje widzi osoba
    assert client.get(f"{panel}/{aid}").status_code == 403
    assert client.post(f"/account/volunteering/{aid}/withdraw", data={"reason": "Plany"}).status_code == 303
    assert "Wycofane" in client.get(location).get_data(as_text=True)


def test_panel_offer_views(app, client, world):
    w = world
    _login(client, "owner@example.com")
    base = f"/panel/shelters/{w['sid']}/volunteering"
    assert client.get(base).status_code == 200
    assert client.post(f"{base}/open").status_code == 303                   # bez oferty: komunikat
    saved = client.post(base, data={**OFFER})
    assert saved.status_code == 303
    assert client.post(f"{base}/open").status_code == 303
    assert "Nabór otwarty" in client.get(base).get_data(as_text=True)
    assert client.post(f"{base}/close", data={"reason": "Komplet"}).status_code == 303
    assert client.get(f"/shelters/{w['sid']}/volunteering").status_code == 200   # oferta zostaje, nabór zamknięty
    assert "Nabór zamknięty" in client.get(f"/shelters/{w['sid']}/volunteering").get_data(as_text=True)


def test_public_offer_hidden_for_unapproved_shelter(app, client, world):
    w = world
    pending = _shelter(app, w["owner"], w["admin"], "Oczekująca", approve=False)
    _run(app, UpdateShelterVolunteeringOfferCommand, actor_id=w["owner"], shelter_id=pending, **OFFER)
    assert client.get(f"/shelters/{pending}/volunteering").status_code == 404
    assert client.get("/shelters/9999/volunteering").status_code == 404
