"""Jednorazowo podmienia zdjęcia-zaślepki (img/demo-dog.svg, img/demo-cat.svg)
na zdjęcia poglądowe z static/img/animals/ w już istniejącej bazie.

Uruchomienie (w folderze projektu, z aktywnym .venv):
    python update_demo_photos.py
Można uruchamiać wielokrotnie. Zdjęcia dodane przez użytkowników nie są ruszane.
"""
from sqlalchemy import text

from database import create_engine_from_url
from operations.demo.animals import photo_for

engine = create_engine_from_url()
with engine.begin() as conn:
    rows = conn.execute(text("""
        SELECT p.id, a.species FROM animal_photos p JOIN animals a ON a.id = p.animal_id
        WHERE p.file_path IN ('img/demo-dog.svg', 'img/demo-cat.svg')
        ORDER BY p.id""")).fetchall()
    counters = {"Dog": 0, "Cat": 0}
    for pid, species in rows:
        conn.execute(text("UPDATE animal_photos SET file_path = :f WHERE id = :i"),
                     {"f": photo_for(species, counters[species]), "i": pid})
        counters[species] += 1
print(f"Podmieniono zdjęć: {len(rows)}")
