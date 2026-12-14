"""Dane demo wolontariatu (M6): oferty placówek i zgłoszenia w każdym statusie."""

from operations.demo.animals import KOCIE_SERCE, PRZYJAZNA, PSISKO

# (placówka, autor oferty, oferta, czy otworzyć nabór)
OFFERS = [
    (
        PRZYJAZNA,
        "pracownik1@demo.pl",
        dict(
            description="Zostań częścią zespołu, który codziennie dba o zwierzęta w naszym schronisku.",
            forms_of_help="Spacery z psami, Karmienie i sprzątanie boksów, Socjalizacja kotów, Pomoc przy wydarzeniach adopcyjnych",
            requirements="Zapoznanie się z regulaminem schroniska\nUdział we wdrożeniu przed pierwszym dyżurem\nRegularność, na przykład raz w tygodniu",
            age_rules="Osoby pełnoletnie. W formularzu potwierdzasz oświadczeniem, że spełniasz wymagania wieku.",
            onboarding_info="Po wysłaniu zgłoszenia pracownik skontaktuje się z Tobą i umówi wdrożenie w sobotę o 10:00.",
            contact_info="wolontariat@przyjaznalapa.example, 22 123 45 67",
        ),
        True,
    ),
    (
        PSISKO,
        "pracowniczka1@demo.pl",
        dict(
            description="Szukamy osób do pomocy przy psach seniorach i przy zdjęciach do ogłoszeń.",
            forms_of_help="Spacery z psami, Pomoc przy zdjęciach i opisach",
            requirements="Doświadczenie z psami mile widziane",
            age_rules="Od 16 lat, osoby niepełnoletnie z pisemną zgodą opiekuna.",
            onboarding_info="Krótka rozmowa i dwa dyżury próbne z opiekunem.",
            contact_info="kontakt@psisko.example",
        ),
        True,
    ),
    (
        KOCIE_SERCE,
        "pracownik2@demo.pl",
        dict(
            description="Dom tymczasowy dla kotów seniorów. Nabór chwilowo zamknięty, bo mamy komplet pomocników.",
            forms_of_help="Socjalizacja kotów, Pomoc w domu tymczasowym",
            requirements="Spokój, cierpliwość, brak alergii na koty",
            age_rules="Osoby pełnoletnie.",
            onboarding_info="Wizyta zapoznawcza w domu tymczasowym.",
            contact_info="adopcje@kocieserce.example",
        ),
        False,
    ),
]

# (placówka, e-mail osoby, formy pomocy, dostępność, doświadczenie, wiadomość, docelowy stan, obsługujący)
# Stany: Submitted, InContact, Accepted, Rejected, Withdrawn, Ended.
APPLICATIONS = [
    (PRZYJAZNA, "anna@demo.pl", "Spacery z psami, Karmienie i sprzątanie boksów",
     "Wtorki i czwartki po 16:00", "Dwa lata w innym schronisku.", "Chętnie pomogę regularnie.",
     "Accepted", "pracownik1@demo.pl"),
    (PRZYJAZNA, "jan@demo.pl", "Spacery z psami",
     "Soboty rano", "", "", "InContact", "pracownik1@demo.pl"),
    (PRZYJAZNA, "ewa@demo.pl", "Socjalizacja kotów",
     "Co drugi weekend", "Mam dwa koty.", "Chciałabym oswajać kocięta.", "Submitted", ""),
    (PRZYJAZNA, "karol@demo.pl", "Pomoc przy wydarzeniach adopcyjnych",
     "Raz w miesiącu", "", "", "Rejected", "pracownik2@demo.pl"),
    (PSISKO, "ewa@demo.pl", "Spacery z psami",
     "Środy po pracy", "Mam psa od 5 lat.", "", "Withdrawn", ""),
    (PSISKO, "magda.zielinska@demo.example", "Pomoc przy zdjęciach i opisach",
     "Weekendy", "Fotografuję amatorsko.", "Mogę robić zdjęcia podopiecznym.", "Submitted", ""),
    (PSISKO, "tomasz.wrobel@demo.example", "Spacery z psami",
     "Poniedziałki", "", "", "Ended", "pracowniczka1@demo.pl"),
]
