"""Testy M4: ulubione (favorites)."""

import pytest

from operations.adoption.AddAnimalToFavoritesCommand import AddAnimalToFavoritesCommand
from operations.adoption.ListMyFavoriteAnimalsQuery import ListMyFavoriteAnimalsQuery
from operations.adoption.RemoveAnimalFromFavoritesCommand import RemoveAnimalFromFavoritesCommand
from operations.animal.AddAnimalPhotoCommand import AddAnimalPhotoCommand
from operations.animal.CreateAnimalProfileCommand import CreateAnimalProfileCommand
from operations.animal.PublishAnimalProfileCommand import PublishAnimalProfileCommand
from operations.animal.UpdateAnimalProfileCommand import UpdateAnimalProfileCommand
from operations.errors import NotFoundError
from operations.shelter.ApproveShelterRegistrationCommand import ApproveShelterRegistrationCommand
from operations.shelter.SubmitShelterRegistrationCommand import SubmitShelterRegistrationCommand
from operations.user.CreateUserCommand import CreateUserCommand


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


def _user(app, email, *, is_admin=False):
    return _run(
        app, CreateUserCommand, email=email, password="demo1234",
        first_name="Jan", last_name=email.split("@")[0], is_admin=is_admin,
    )


def _shelter(app, owner, name, *, approve_by=None, city="Warszawa", voivodeship="mazowieckie"):
    sid = _run(
        app, SubmitShelterRegistrationCommand, actor_id=owner, name=name,
        street_address="ul. Testowa 1", postal_code="00-001", city=city,
        voivodeship=voivodeship, contact_email="kontakt@example.com",
    )
    if approve_by:
        _run(app, ApproveShelterRegistrationCommand, actor_id=approve_by, shelter_id=sid)
    return sid


def _published_animal(app, actor, shelter_id, name="Burek"):
    """Tworzy opublikowaną kartę zwierzęcia z zdjęciem."""
    animal_id = _run(
        app, CreateAnimalProfileCommand, actor_id=actor, shelter_id=shelter_id,
        name=name, species="Dog",
    )
    _run(
        app, UpdateAnimalProfileCommand, actor_id=actor, shelter_id=shelter_id,
        animal_id=animal_id, name=name, species="Dog", sex="Male",
        description="Opis.", daily_needs="Potrzeby.", breed="Mieszaniec",
        size="Medium", age_min_months=24, age_max_months=36,
    )
    _run(
        app, AddAnimalPhotoCommand, actor_id=actor, shelter_id=shelter_id,
        animal_id=animal_id, file_path=f"uploads/animals/{name}.jpg", alt_text="Zdjęcie",
    )
    _run(
        app, PublishAnimalProfileCommand, actor_id=actor, shelter_id=shelter_id,
        animal_id=animal_id,
    )
    return animal_id


def test_add_to_favorites_requires_visible_animal(app):
    """Nie można dodać do ulubionych szkicu lub zwierzęcia z niezatwierdzonej placówki."""
    admin = _user(app, "admin_fav@example.com", is_admin=True)
    owner = _user(app, "owner_fav@example.com")
    user = _user(app, "user_fav@example.com")

    # Placówka Pending
    shelter_pending = _shelter(app, owner, "Pending Shelter")
    draft_animal = _run(
        app, CreateAnimalProfileCommand, actor_id=owner, shelter_id=shelter_pending,
        name="Szkic", species="Dog",
    )
    with pytest.raises(NotFoundError):
        _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=draft_animal)

    # Placówka Approved, ale kartą jest szkic
    shelter_approved = _shelter(app, owner, "Approved Shelter", approve_by=admin)
    draft_animal2 = _run(
        app, CreateAnimalProfileCommand, actor_id=owner, shelter_id=shelter_approved,
        name="Szkic2", species="Dog",
    )
    with pytest.raises(NotFoundError):
        _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=draft_animal2)


def test_favorites_add_remove_list(app):
    """Dodawanie, usuwanie i listowanie ulubionych."""
    admin = _user(app, "admin_fav2@example.com", is_admin=True)
    owner = _user(app, "owner_fav2@example.com")
    user = _user(app, "user_fav2@example.com")

    shelter = _shelter(app, owner, "Shelter Fav", approve_by=admin)
    animal1 = _published_animal(app, owner, shelter, "Pies1")
    animal2 = _published_animal(app, owner, shelter, "Pies2")

    # Pusta lista
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert result["items"] == []

    # Dodaj pierwszego
    _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=animal1)
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 1
    assert result["items"][0]["id"] == animal1
    assert result["items"][0]["available"] is True

    # Dodaj drugiego
    _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=animal2)
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 2

    # Idempotentne dodawanie tego samego
    _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=animal1)
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 2

    # Usuń pierwszego
    _run(app, RemoveAnimalFromFavoritesCommand, user_id=user, animal_id=animal1)
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 1
    assert result["items"][0]["id"] == animal2

    # Usuń nieistniejące (idempotentne)
    _run(app, RemoveAnimalFromFavoritesCommand, user_id=user, animal_id=9999)
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 1


def test_favorites_show_hidden_as_unavailable(app):
    """Ukryte zwierzę na liście ulubionych pokazuje się jako niedostępne."""
    admin = _user(app, "admin_fav3@example.com", is_admin=True)
    owner = _user(app, "owner_fav3@example.com")
    user = _user(app, "user_fav3@example.com")

    shelter = _shelter(app, owner, "Shelter Fav3", approve_by=admin)
    animal = _published_animal(app, owner, shelter, "HiddenPies")

    _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=animal)

    # Ukryj zwierzę
    from operations.animal.HideAnimalProfileCommand import HideAnimalProfileCommand
    _run(app, HideAnimalProfileCommand, actor_id=admin, animal_id=animal, reason="Test")

    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert len(result["items"]) == 1
    assert result["items"][0]["available"] is False
    assert result["items"][0]["availability_label"] == "Niedostępne"

    # Odkryj
    from operations.animal.UnhideAnimalProfileCommand import UnhideAnimalProfileCommand
    _run(app, UnhideAnimalProfileCommand, actor_id=admin, animal_id=animal)

    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user)
    assert result["items"][0]["available"] is True
    assert result["items"][0]["availability_label"] == "Available"


def test_favorites_pagination(app):
    """Paginacja na liście ulubionych."""
    admin = _user(app, "admin_fav4@example.com", is_admin=True)
    owner = _user(app, "owner_fav4@example.com")
    user = _user(app, "user_fav4@example.com")

    shelter = _shelter(app, owner, "Shelter Fav4", approve_by=admin)

    # Dodaj 3 zwierzęta
    animals = []
    for i in range(3):
        a = _published_animal(app, owner, shelter, f"Pies{i}")
        animals.append(a)
        _run(app, AddAnimalToFavoritesCommand, user_id=user, animal_id=a)

    # Strona 1, limit 2
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user, page=1, limit=2)
    assert len(result["items"]) == 2
    assert result["pagination"]["total"] == 3
    assert result["pagination"]["total_pages"] == 2
    assert result["pagination"]["has_next"] is True

    # Strona 2
    result = _run(app, ListMyFavoriteAnimalsQuery, user_id=user, page=2, limit=2)
    assert len(result["items"]) == 1
    assert result["pagination"]["has_next"] is False
    assert result["pagination"]["has_previous"] is True