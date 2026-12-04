"""Testy jednostkowe logiki dopasowania (matching.py).

Pokrywa wszystkie przypadki z tabeli 'Przykładowe reguły dopasowania'
w REQUIREMENTS §11.
"""

import unittest
from operations.adoption.matching import evaluate


class TestMatching(unittest.TestCase):
    def setUp(self):
        # Puste profile/wymagania dla testów
        self.empty_profile = {}
        self.empty_req = {}

    # --- Tabela z REQUIREMENTS §11 ---

    def test_cat_owner_dog_dislikes_cats_mismatch(self):
        """Kandydat ma kota, a pies nie akceptuje kotów -> Rozbieżność."""
        profile = {"has_cats": "1"}
        req = {"good_with_cats": "No"}
        result = evaluate(profile, req)
        cats = next(r for r in result if r["criterion"] == "cats")
        self.assertEqual(cats["category"], "Mismatch")
        self.assertIn("nie akceptuje kot", cats["explanation"])

    def test_cat_owner_dog_unknown_cats_nodata(self):
        """Kandydat ma kota, reakcja psa na koty nieznana -> Brak danych."""
        profile = {"has_cats": "1"}
        req = {"good_with_cats": "Unknown"}
        result = evaluate(profile, req)
        cats = next(r for r in result if r["criterion"] == "cats")
        self.assertEqual(cats["category"], "NoData")
        self.assertIn("nieznana", cats["explanation"])

    def test_requires_experience_candidate_none_mismatch(self):
        """Zwierzę wymaga doświadczenia, kandydat brak -> Rozbieżność."""
        profile = {"experience": "None"}
        req = {"min_experience": "Experienced"}
        result = evaluate(profile, req)
        exp = next(r for r in result if r["criterion"] == "experience")
        self.assertEqual(exp["category"], "Mismatch")
        self.assertIn("większego doświadczenia", exp["explanation"])

    def test_activity_matches_match(self):
        """Deklarowana aktywność odpowiada wymaganej -> Zgodność."""
        profile = {"activity_level": "Medium"}
        req = {"activity_level": "Medium"}
        result = evaluate(profile, req)
        act = next(r for r in result if r["criterion"] == "activity")
        self.assertEqual(act["category"], "Match")
        self.assertIn("odpowiada potrzebom", act["explanation"])

    def test_no_answer_special_care_nodata(self):
        """Kandydat nie odpowiedział na szczególną opiekę -> Brak danych."""
        profile = {"special_care_ready": ""}
        req = {"special_care_required": "Yes"}
        result = evaluate(profile, req)
        sc = next(r for r in result if r["criterion"] == "special_care")
        self.assertEqual(sc["category"], "NoData")
        self.assertIn("Nie podałeś gotowości", sc["explanation"])

    def test_no_cat_cat_checked_notapplicable(self):
        """Kandydat nie ma kota, sprawdzana obecność kota -> Nie dotyczy."""
        profile = {"has_cats": "0"}
        req = {"good_with_cats": "Yes"}
        result = evaluate(profile, req)
        cats = next(r for r in result if r["criterion"] == "cats")
        self.assertEqual(cats["category"], "NotApplicable")
        self.assertIn("Nie masz kotów", cats["explanation"])

    # --- Dodatkowe przypadki brzegowe ---

    def test_child_owner_dog_likes_children_match(self):
        """Kandydat ma dzieci, pies lubi dzieci -> Zgodność."""
        profile = {"has_children": "1"}
        req = {"good_with_children": "Yes"}
        result = evaluate(profile, req)
        ch = next(r for r in result if r["criterion"] == "children")
        self.assertEqual(ch["category"], "Match")

    def test_child_owner_dog_dislikes_children_mismatch(self):
        """Kandydat ma dzieci, pies nie lubi dzieci -> Rozbieżność."""
        profile = {"has_children": "1"}
        req = {"good_with_children": "No"}
        result = evaluate(profile, req)
        ch = next(r for r in result if r["criterion"] == "children")
        self.assertEqual(ch["category"], "Mismatch")

    def test_no_children_dog_dislikes_children_match(self):
        """Kandydat nie ma dzieci, pies nie lubi dzieci -> Zgodność (nie dotyczy w sensie biznesowym, ale Match)."""
        profile = {"has_children": "0"}
        req = {"good_with_children": "No"}
        result = evaluate(profile, req)
        ch = next(r for r in result if r["criterion"] == "children")
        self.assertEqual(ch["category"], "Match")

    def test_experience_none_requires_basic_mismatch(self):
        """Kandydat None, wymaga Basic -> Rozbieżność."""
        profile = {"experience": "None"}
        req = {"min_experience": "Basic"}
        result = evaluate(profile, req)
        exp = next(r for r in result if r["criterion"] == "experience")
        self.assertEqual(exp["category"], "Mismatch")

    def test_experience_basic_requires_basic_match(self):
        """Kandydat Basic, wymaga Basic -> Zgodność."""
        profile = {"experience": "Basic"}
        req = {"min_experience": "Basic"}
        result = evaluate(profile, req)
        exp = next(r for r in result if r["criterion"] == "experience")
        self.assertEqual(exp["category"], "Match")

    def test_experience_experienced_requires_basic_match(self):
        """Kandydat Experienced, wymaga Basic -> Zgodność."""
        profile = {"experience": "Experienced"}
        req = {"min_experience": "Basic"}
        result = evaluate(profile, req)
        exp = next(r for r in result if r["criterion"] == "experience")
        self.assertEqual(exp["category"], "Match")

    def test_activity_low_requires_high_mismatch(self):
        """Aktywność Low, wymaga High -> Rozbieżność (różnica 2 poziomy)."""
        profile = {"activity_level": "Low"}
        req = {"activity_level": "High"}
        result = evaluate(profile, req)
        act = next(r for r in result if r["criterion"] == "activity")
        self.assertEqual(act["category"], "Mismatch")

    def test_activity_medium_requires_high_match(self):
        """Aktywność Medium, wymaga High -> Zgodność (różnica 1 poziom)."""
        profile = {"activity_level": "Medium"}
        req = {"activity_level": "High"}
        result = evaluate(profile, req)
        act = next(r for r in result if r["criterion"] == "activity")
        self.assertEqual(act["category"], "Match")

    def test_activity_high_requires_low_mismatch(self):
        """Aktywność High, wymaga Low -> Rozbieżność (różnica 2 poziomy)."""
        profile = {"activity_level": "High"}
        req = {"activity_level": "Low"}
        result = evaluate(profile, req)
        act = next(r for r in result if r["criterion"] == "activity")
        self.assertEqual(act["category"], "Mismatch")

    def test_empty_profile_all_nodata_or_notapplicable(self):
        """Pusty profil -> wszędzie NoData lub NotApplicable."""
        result = evaluate({}, {})
        for r in result:
            self.assertIn(r["category"], ("NoData", "NotApplicable"))

    def test_unknown_requirements_all_nodata(self):
        """Wszystkie wymagania Unknown -> NoData."""
        profile = {"has_children": "1", "has_dogs": "1", "has_cats": "1"}
        req = {
            "good_with_children": "Unknown",
            "good_with_dogs": "Unknown",
            "good_with_cats": "Unknown",
            "special_care_required": "Unknown",
        }
        result = evaluate(profile, req)
        for r in result:
            if r["criterion"] in ("children", "dogs", "cats", "special_care"):
                self.assertEqual(r["category"], "NoData")

    def test_integer_values_from_db(self):
        """Wartości int z bazy danych (1/0) działają poprawnie."""
        profile = {"has_children": 1, "has_dogs": 0, "has_cats": 1}
        req = {"good_with_children": "Yes", "good_with_dogs": "No", "good_with_cats": "Unknown"}
        result = evaluate(profile, req)
        ch = next(r for r in result if r["criterion"] == "children")
        dg = next(r for r in result if r["criterion"] == "dogs")
        ct = next(r for r in result if r["criterion"] == "cats")
        self.assertEqual(ch["category"], "Match")
        self.assertEqual(dg["category"], "Match")
        self.assertEqual(ct["category"], "NoData")

    def test_all_six_criteria_present(self):
        """Wynik zawiera zawsze 6 kryteriów."""
        result = evaluate({}, {})
        self.assertEqual(len(result), 6)
        criteria = {r["criterion"] for r in result}
        self.assertEqual(criteria, {"children", "dogs", "cats", "experience", "activity", "special_care"})


if __name__ == "__main__":
    unittest.main()