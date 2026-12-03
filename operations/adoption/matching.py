"""Logika dopasowania profilu adopcyjnego do wymagań zwierzęcia.

Czysta funkcja bez SQL, łatwa do testowania jednostkowego.
Wersja reguł: 1 (inkrementuj przy zmianie logiki).
"""

from typing import Any


RULES_VERSION = 1

CRITERIA = [
    "children",
    "dogs",
    "cats",
    "experience",
    "activity",
    "special_care",
]

# Mapowanie pól profilu na kryteria i pola wymagań zwierzęcia.
CRITERION_MAP = {
    "children": {
        "profile_key": "has_children",
        "req_key": "good_with_children",
        "profile_true": "1",
        "profile_false": "0",
    },
    "dogs": {
        "profile_key": "has_dogs",
        "req_key": "good_with_dogs",
        "profile_true": "1",
        "profile_false": "0",
    },
    "cats": {
        "profile_key": "has_cats",
        "req_key": "good_with_cats",
        "profile_true": "1",
        "profile_false": "0",
    },
    "special_care": {
        "profile_key": "special_care_ready",
        "req_key": "special_care_required",
        "profile_true": "1",
        "profile_false": "0",
    },
}


# Wyjaśnienia po polsku dla każdego kryterium i wyniku.
EXPLANATIONS = {
    "children": {
        "Match": "Deklarujesz posiadanie dzieci, a zwierzę akceptuje dzieci.",
        "Mismatch": "Deklarujesz posiadanie dzieci, ale zwierzę nie akceptuje dzieci. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Deklarujesz posiadanie dzieci, ale reakcja zwierzęcia na dzieci jest nieznana. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Nie masz dzieci, więc to kryterium nie ma zastosowania.",
    },
    "dogs": {
        "Match": "Masz psy, a zwierzę akceptuje psy.",
        "Mismatch": "Masz psy, ale zwierzę nie akceptuje psów. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Masz psy, ale reakcja zwierzęcia na psy jest nieznana. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Nie masz psów, więc to kryterium nie ma zastosowania.",
    },
    "cats": {
        "Match": "Masz koty, a zwierzę akceptuje koty.",
        "Mismatch": "Masz koty, ale zwierzę nie akceptuje kotów. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Masz koty, ale reakcja zwierzęcia na koty jest nieznana. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Nie masz kotów, więc to kryterium nie ma zastosowania.",
    },
    "experience": {
        "Match": "Twoje doświadczenie spełnia wymagania zwierzęcia.",
        "Mismatch": "Zwierzę wymaga większego doświadczenia, niż posiadasz. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Nie podałeś doświadczenia lub zwierzę nie ma ustalonych wymagań. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Zwierzę nie ma wymagań co do doświadczenia.",
    },
    "activity": {
        "Match": "Twoja aktywność odpowiada potrzebom zwierzęcia.",
        "Mismatch": "Zwierzę wymaga innego poziomu aktywności. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Nie podałeś aktywności lub zwierzę nie ma ustalonych potrzeb. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Zwierzę nie ma ustalonych potrzeb aktywności.",
    },
    "special_care": {
        "Match": "Jesteś gotowy na szczególną opiekę, a zwierzę jej wymaga.",
        "Mismatch": "Zwierzę wymaga szczególnej opieki, ale nie jesteś na nią gotowy. Rozmowa ze schroniskiem konieczna.",
        "NoData": "Nie podałeś gotowości na szczególną opiekę lub nie wiadomo, czy zwierzę jej wymaga. Należy to omówić ze schroniskiem.",
        "NotApplicable": "Zwierzę nie wymaga szczególnej opieki.",
    },
}


# Hierarchia doświadczenia i aktywności do porównania.
EXPERIENCE_ORDER = {"None": 0, "Basic": 1, "Experienced": 2}
ACTIVITY_ORDER = {"Low": 0, "Medium": 1, "High": 2}


def _evaluate_tri_state(
    profile_value: str | int,
    req_value: str,
    criterion: str,
) -> str:
    """Ocenia kryterium trójstanowe (children, dogs, cats, special_care).

    profile_value: "1"/1 (tak), "0"/0 (nie), ""/None (brak odpowiedzi)
    req_value: "Yes", "No", "Unknown"
    """
    # Normalizuj profile_value do stringa
    if isinstance(profile_value, int):
        profile_value = str(profile_value)
    elif profile_value is None:
        profile_value = ""

    # Brak odpowiedzi w profilu lub Unknown w wymaganiach -> NoData
    if profile_value == "" or req_value == "Unknown":
        return "NoData"

    profile_yes = profile_value == "1"
    req_yes = req_value == "Yes"
    req_no = req_value == "No"

    # Dla children/dogs/cats: profile_yes = ma dzieci/psy/koty
    #   req_yes = zwierzę akceptuje, req_no = nie akceptuje
    #   profile_yes + req_yes = Match
    #   profile_yes + req_no = Mismatch
    #   profile_no + req_no = Match (nie ma, a nie lubi -> OK)
    #   profile_no + req_yes = NotApplicable (nie ma, a lubi -> nie dotyczy)
    #
    # Dla special_care: profile_yes = gotowy na opiekę, req_yes = wymaga opieki
    #   profile_yes + req_yes = Match
    #   profile_yes + req_no = NotApplicable (gotowy, ale nie wymagane)
    #   profile_no + req_yes = Mismatch (niegotowy, a wymagane)
    #   profile_no + req_no = Match (niegotowy, nie wymagane)

    if criterion == "special_care":
        if profile_yes and req_yes:
            return "Match"
        if profile_yes and req_no:
            return "NotApplicable"
        if not profile_yes and req_yes:
            return "Mismatch"
        if not profile_yes and req_no:
            return "Match"
        return "NoData"

    # children, dogs, cats
    if profile_yes and req_yes:
        return "Match"
    if profile_yes and req_no:
        return "Mismatch"
    if not profile_yes and req_no:
        return "Match"
    if not profile_yes and req_yes:
        return "NotApplicable"
    return "NoData"


def _evaluate_experience(
    profile_value: str | int,
    req_value: str | None,
) -> str:
    """Ocenia doświadczenie (None/Basic/Experienced)."""
    if isinstance(profile_value, int):
        profile_value = str(profile_value)
    if profile_value == "" or req_value is None:
        return "NoData"

    profile_level = EXPERIENCE_ORDER.get(profile_value, 0)
    req_level = EXPERIENCE_ORDER.get(req_value, 0)

    if profile_level >= req_level:
        return "Match"
    return "Mismatch"


def _evaluate_activity(
    profile_value: str | int,
    req_value: str | None,
) -> str:
    """Ocenia aktywność (Low/Medium/High) – musi się zgadzać lub być bliżej."""
    if isinstance(profile_value, int):
        profile_value = str(profile_value)
    if profile_value == "" or req_value is None:
        return "NoData"

    profile_level = ACTIVITY_ORDER.get(profile_value, 0)
    req_level = ACTIVITY_ORDER.get(req_value, 0)

    # Dopuszczamy różnicę 1 poziom (Medium vs High/Low) jako Match
    if abs(profile_level - req_level) <= 1:
        return "Match"
    return "Mismatch"


def evaluate(profile: dict[str, Any] | None, requirements: dict[str, Any] | None) -> list[dict]:
    """Główna funkcja dopasowania.

    Args:
        profile: dict z kluczami has_children, has_dogs, has_cats, experience,
                 activity_level, special_care_ready, additional_info
                 Wartości: "1"/"0"/"" dla trójstanowych, "None"/"Basic"/"Experienced"/""
                 dla experience, "Low"/"Medium"/"High"/"" dla activity.
        requirements: dict z kluczami good_with_children, good_with_dogs, good_with_cats,
                      activity_level, min_experience, special_care_required
                      Wartości: "Yes"/"No"/"Unknown", "Low"/"Medium"/"High"/None,
                      "None"/"Basic"/"Experienced"/None.

    Returns:
        Lista słowników: [{criterion, category, explanation}, ...]
        criterion: nazwa z CRITERIA
        category: "Match" | "Mismatch" | "NoData" | "NotApplicable"
        explanation: tekst po polsku
    """
    if profile is None:
        profile = {}
    if requirements is None:
        requirements = {}

    results = []

    # Trójstanowe: children, dogs, cats, special_care
    for criterion in ("children", "dogs", "cats", "special_care"):
        mapping = CRITERION_MAP[criterion]
        p_val = profile.get(mapping["profile_key"], "")
        r_val = requirements.get(mapping["req_key"], "Unknown")
        category = _evaluate_tri_state(p_val, r_val, criterion)
        results.append({
            "criterion": criterion,
            "category": category,
            "explanation": EXPLANATIONS[criterion][category],
        })

    # Doświadczenie
    exp_category = _evaluate_experience(
        profile.get("experience", ""),
        requirements.get("min_experience"),
    )
    results.append({
        "criterion": "experience",
        "category": exp_category,
        "explanation": EXPLANATIONS["experience"][exp_category],
    })

    # Aktywność
    act_category = _evaluate_activity(
        profile.get("activity_level", ""),
        requirements.get("activity_level"),
    )
    results.append({
        "criterion": "activity",
        "category": act_category,
        "explanation": EXPLANATIONS["activity"][act_category],
    })

    return results