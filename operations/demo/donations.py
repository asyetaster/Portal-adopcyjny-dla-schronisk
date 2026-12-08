"""Dane demo wsparcia finansowego (M8): ustawienia placówek i wpłaty w każdym statusie."""

from operations.demo.animals import KOCIE_SERCE, PRZYJAZNA

TERMS = (
    "Wpłaty finansują bieżącą opiekę nad zwierzętami: karmę, leczenie, szczepienia "
    "i utrzymanie boksów. Wpłata wskazująca zwierzę wspiera jego opiekę, ale nie daje "
    "pierwszeństwa w adopcji. Zwrot jest możliwy w ciągu 14 dni po kontakcie z placówką."
)

# (nazwa placówki, autor ustawień, ustawienia, czy admin włącza wpłaty, statystyki publiczne)
SETTINGS = [
    (
        PRZYJAZNA,
        "pracownik1@demo.pl",
        dict(
            recipient_name="Schronisko „Przyjazna Łapa” (Fundacja Przyjazna Łapa)",
            provider_recipient_id="",
            suggested_amounts="2000,5000,10000",
            min_amount=500,
            max_amount=500000,
            terms_text=TERMS,
            support_contact="wplaty@przyjaznalapa.example",
            fees_info="Prowizja operatora płatności pomniejsza kwotę, którą otrzymuje schronisko.",
        ),
        True,
        True,
    ),
    (
        KOCIE_SERCE,
        "pracownik2@demo.pl",
        dict(
            recipient_name="Fundacja Kocie Serce",
            provider_recipient_id="",
            suggested_amounts="1500,3000",
            min_amount=1000,
            terms_text=TERMS,
            support_contact="adopcje@kocieserce.example",
        ),
        False,  # czeka na włączenie przez administratora
        False,
    ),
]

# (darczyńca, kwota w groszach, czy na zwierzę, zdarzenia operatora: (status, suma zwrotów))
DONATIONS = [
    ("anna@demo.pl", 5000, True, [("Succeeded", 0)]),
    ("anna@demo.pl", 2000, False, [("Succeeded", 0)]),
    ("jan@demo.pl", 10000, False, [("Succeeded", 0), ("PartiallyRefunded", 4000)]),
    ("jan@demo.pl", 2000, True, [("Failed", 0)]),
    ("ewa@demo.pl", 5000, True, [("Succeeded", 0), ("Refunded", 5000)]),
    ("ewa@demo.pl", 3000, False, [("Cancelled", 0)]),
    ("ewa@demo.pl", 2500, False, []),  # Pending: płatność rozpoczęta, bez potwierdzenia
]
