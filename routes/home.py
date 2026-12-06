"""Strona główna: wyszukiwarka, najnowsze karty zwierząt i liczby portalu."""

from flask import Flask

from labels import LABELS
from operations.animal.SearchAnimalsQuery import SearchAnimalsQuery
from operations.shelter.SearchSheltersQuery import SearchSheltersQuery
from web import page

LATEST_ANIMALS = 6


def register(app: Flask) -> None:
    @app.get("/")
    @page("home.html")
    def home(search_animals: SearchAnimalsQuery, search_shelters: SearchSheltersQuery):
        latest = search_animals.execute(sort="published", limit=LATEST_ANIMALS)
        # Zatwierdzone placówki (jak w publicznym katalogu); potrzebna tylko liczba.
        shelters = search_shelters.execute(limit=1)
        return {
            "animals": latest["items"],
            "total_animals": latest["pagination"]["total"],
            "total_shelters": shelters["pagination"]["total"],
            "species_labels": LABELS["species"],
        }
