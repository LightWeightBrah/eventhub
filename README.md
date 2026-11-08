# EventHub

Platforma wydarzeń i biletów – projekt referencyjny z laboratoriów **Aplikacje WWW** (UWM Olsztyn, semestr 2026Z).
Django 6.1 + Django REST Framework, SQLite.

Zakres na tę chwilę: Lab 1–5 (projekt i aplikacja `events`, modele `Category`, `Event` i `Tag` (M2M), Django Admin,
zapytania ORM, szablony MVT, ręczny `EventSerializer`, serializatory `ModelSerializer` z walidacją
oraz REST API na widokach funkcyjnych `@api_view`). Kolejne laby będą dopisywane w kolejnych commitach.

## Uruchomienie (Windows, PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```

Adresy: <http://127.0.0.1:8000/events/> (lista), <http://127.0.0.1:8000/events/about/>, <http://127.0.0.1:8000/admin/>.

## REST API (Lab 5)

| Endpoint | Metody | Opis |
|---|---|---|
| `/events/api/events/` | GET, POST | lista wydarzeń (filtry: `?category=<id>`, `?tag=<slug>`, `?free=true`), tworzenie |
| `/events/api/events/<id>/` | GET, PUT, PATCH, DELETE | szczegóły, edycja, usuwanie wydarzenia |
| `/events/api/categories/` | GET, POST | lista kategorii z liczbą wydarzeń, tworzenie |
| `/events/api/categories/<id>/` | GET, PUT, PATCH, DELETE | kategoria (nie można usunąć kategorii z wydarzeniami) |
| `/events/api/tags/` | GET, POST | lista tagów, tworzenie |

## Przydatne polecenia

```powershell
python -m events.orm_queries              # zapytania QuerySet z Lab 2
python manage.py serializer_shell_test    # generuje events/docs/serializer_shell_test.md (Lab 4)
```

## Zrzuty ekranu

### Strona WWW (szablony MVT, Lab 3)

Lista wydarzeń z wyszukiwarką i menu kategorii:

![Lista wydarzeń](docs/screenshots/01_lista_wydarzen.png)

Szczegóły wydarzenia z sekcją „Podobne wydarzenia”:

![Szczegóły wydarzenia](docs/screenshots/02_szczegoly_wydarzenia.png)

Wydarzenia przefiltrowane po kategorii (aktywna kategoria wyróżniona):

![Kategoria](docs/screenshots/03_kategoria.png)

### REST API (DRF Browsable API, Lab 5)

`GET /events/api/events/` – lista wydarzeń (`EventListSerializer`: `short_description`, `tags_count`, `is_free`):

![API – lista wydarzeń](docs/screenshots/04_api_lista_wydarzen.png)

`GET /events/api/events/?tag=python` – filtrowanie po tagu:

![API – filtr po tagu](docs/screenshots/05_api_filtr_tag.png)

`GET /events/api/events/1/` – szczegóły wydarzenia (`EventModelSerializer`: `tags_details`, `days_until_event`):

![API – szczegóły wydarzenia](docs/screenshots/06_api_szczegoly_wydarzenia.png)

`GET /events/api/categories/` – kategorie z liczbą wydarzeń:

![API – kategorie](docs/screenshots/07_api_kategorie.png)

`GET /events/api/tags/` – lista tagów:

![API – tagi](docs/screenshots/08_api_tagi.png)
