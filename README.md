# Portal-adopcyjny-dla-schronisk
Platforma, na której schroniska publikują zwierzęta dostępne do adopcji, a użytkownicy wyszukują podopiecznych i zgłaszają zainteresowanie.

https://asyetaster.pythonanywhere.com/login

# Instalacja Linux

## Instalacja od zera (jednorazowo)

Wymagania: Python 3.11 lub nowszy (`python3 --version`). Polecenia uruchamiaj w katalogu projektu.

```bash
python3 -m venv .venv               # środowisko wirtualne
source .venv/bin/activate           # aktywacja
pip install -r requirements.txt     # Flask, Flask-WTF, SQLAlchemy
python database.py                  # tworzy app.db i wykonuje migracje (można uruchamiać wielokrotnie)
```

## Uruchamianie (za każdym razem)

```bash
source .venv/bin/activate
flask --app app run --debug         # hot reloading (.py i szablony) + debugger w przeglądarce
```
## Aktualizacja bazy (po `git pull` i przy wdrożeniu)

```bash
python database.py                  # wykonuje tylko nowe pliki z migrations/, danych nie kasuje
```

Cała struktura bazy to pliki `migrations/NNNN_opis.sql`; schemat początkowy
to `0000_initial_schema.sql`. Zmiany dodajemy jako nowy plik (kolejny numer).
Wykonanych migracji nie edytujemy.
Szczegóły na początku `database.py`.

# Instalacja Windows

## Instalacja od zera — **Windows** (PowerShell)

Wymagania: Python 3.11 lub nowszy (`python --version`). Polecenia uruchamiaj w katalogu projektu.

```powershell
python -m venv .venv                # środowisko wirtualne
.\.venv\Scripts\Activate.ps1         # aktywacja
pip install -r requirements.txt     # Flask, Flask-WTF, SQLAlchemy
python database.py                  # tworzy app.db i wykonuje migracje (można uruchamiać wielokrotnie)
```

## Uruchamianie (za każdym razem)

```powershell
.\.venv\Scripts\Activate.ps1
flask --app app run --debug         # hot reloading (.py i szablony) + debugger w przeglądarce
```


# LLM CRUD context generator

Dla szybszego generowania operacji CRUD przez czaty AI dostępny jest generator kontekstu,
który na podstawie CRUD użytkownika (oraz schematu bazy danych) generuje przykład wzorca naszego CRUD-a.

## Użycie Linux

```bash
./crud-context-generator.sh > tmp.txt # bez schematu bazy danych
./crud-context-generator.sh --with-database > tmp.txt # z schematem bazy danych
```

## Użycie windows
```powershell
.\crud-context-generator.ps1 > tmp.txt # bez schematu bazy danych
.\crud-context-generator.ps1 --with-database > tmp.txt # z schematem bazy danych
```

Kontekst w powyższych użyciach generuje się gotowy do skopiowania do pliku tmp.txt
