# EventHub

Platforma wydarzeń i biletów – projekt referencyjny z laboratoriów **Aplikacje WWW** (UWM Olsztyn, semestr 2026Z).
Django 6.1 + Django REST Framework + SimpleJWT + django-filter + drf-spectacular, SQLite.

Zakres: Lab 1–9.

- **Lab 1–3:** projekt i aplikacja `events`, modele `Category` i `Event`, Django Admin, zapytania ORM, szablony MVT.
- **Lab 4–5:** ręczny `EventSerializer`, model `Tag` (M2M), serializatory `ModelSerializer` z walidacją, widoki `@api_view`.
- **Lab 6:** `ModelViewSet` + `DefaultRouter` pod `api/v1/`, akcje `@action`, widoki `APIView` i `generics.*`.
- **Lab 7:** uwierzytelnianie JWT, `OrganizerProfile` (1:1), `Ticket`, rejestracja, `/api/me/`, zmiana hasła.
- **Lab 8:** `EventReview`, własne klasy uprawnień (`events/permissions.py`), check-in i anulowanie biletów.
- **Lab 9:** transakcyjna rezerwacja (`select_for_update`), raport `stats`, zmiana terminu `reschedule`,
  `FilterSet` z filtrami zakresowymi, wyszukiwanie, sortowanie i paginacja, Swagger UI, testy `APITestCase`.

## Uruchomienie (Windows, PowerShell)

```powershell
git clone https://github.com/LightWeightBrah/eventhub.git
cd eventhub
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo
python manage.py runserver
```

Adresy: <http://127.0.0.1:8000/events/> (lista), <http://127.0.0.1:8000/events/about/>,
<http://127.0.0.1:8000/admin/>, <http://127.0.0.1:8000/events/api/v1/> (API Root),
<http://127.0.0.1:8000/api/docs/> (Swagger UI), <http://127.0.0.1:8000/api/redoc/> (Redoc).

### Dane demo

`seed_demo` tworzy kategorie, tagi i wydarzenia (daty zawsze w przyszłości), szkic wydarzenia,
bilety i recenzję oraz dwa konta demo (tylko do lokalnego developmentu):

| Login | Hasło | Rola |
|---|---|---|
| `adam_organizator` | `EventHub-Demo-2026` | organizator 2 wydarzeń i szkicu „Hackathon AI” |
| `ewa_uczestnik` | `EventHub-Demo-2026` | uczestniczka z biletami i recenzją |

## Uwierzytelnianie JWT (Lab 7)

| Endpoint | Metoda | Opis |
|---|---|---|
| `/events/api/register/` | POST | rejestracja (`username`, `email`, `password`, `password_confirm`, `company_name`) |
| `/api/token/` | POST | para tokenów `access` + `refresh` oraz obiekt `user`; w tokenie `username`, `email`, `is_staff` |
| `/api/token/refresh/` | POST | nowy token `access` na podstawie `refresh` |
| `/api/token/verify/` | POST | weryfikacja tokena |
| `/events/api/me/` | GET, PUT, PATCH | dane zalogowanego użytkownika i jego profilu |
| `/events/api/change-password/` | POST | zmiana hasła (`old_password`, `new_password`) |

Chronione endpointy wymagają nagłówka `Authorization: Bearer <access>`.

## REST API v1 (Lab 6–8)

| Endpoint | Metody | Kto może | Opis |
|---|---|---|---|
| `/events/api/v1/events/` | GET, POST | odczyt: każdy, tworzenie: zalogowany | lista wydarzeń z paginacją i filtrami (niżej); organizator ustawiany z tokena |
| `/events/api/v1/events/{id}/` | GET, PUT, PATCH, DELETE | edycja: organizator lub admin | szczegóły (`EventModelSerializer`); cudze szkice zwracają 404 |
| `/events/api/v1/events/upcoming/` | GET | każdy | nadchodzące wydarzenia |
| `/events/api/v1/events/free_events/` | GET | każdy | bezpłatne wydarzenia |
| `/events/api/v1/events/my_organized/` | GET | zalogowany | moje wydarzenia i szkice (`?is_published=false`) |
| `/events/api/v1/events/{id}/publish_toggle/` | POST | organizator | publikacja / ukrycie |
| `/events/api/v1/events/{id}/duplicate/` | POST | organizator | kopia jako szkic na kolejny tydzień |
| `/events/api/v1/events/{id}/manage-tags/` | POST, DELETE | organizator | dopięcie / odpięcie tagu (`{"tag_id": 1}`) |
| `/events/api/v1/events/{id}/book/` | POST | zalogowany | transakcyjna rezerwacja biletu; brak miejsc = **409 Conflict** |
| `/events/api/v1/events/{id}/stats/` | GET | organizator | raport sprzedaży, frekwencji i ocen (`Count`, `Avg`) |
| `/events/api/v1/events/{id}/reschedule/` | POST | organizator | zmiana terminu (`{"new_date": "2027-01-15T18:00:00Z"}`) |
| `/events/api/v1/categories/` (+ `{id}/`, `{id}/events/`) | CRUD, GET | zmiany: admin | kategorie (nie można usunąć kategorii z wydarzeniami) |
| `/events/api/v1/tags/` (+ `{id}/`, `{id}/events/`) | CRUD, GET | zmiany: admin | tagi i wydarzenia z danym tagiem |
| `/events/api/v1/tickets/` (+ `{id}/`) | GET, POST, PUT, PATCH | zalogowany | moje bilety + bilety na moje wydarzenia; `DELETE` zablokowany (405) |
| `/events/api/v1/tickets/{id}/check_in/` | POST | organizator wydarzenia | skasowanie biletu na wejściu (`confirmed` → `used`) |
| `/events/api/v1/tickets/{id}/cancel/` | POST | właściciel biletu | anulowanie najpóźniej 24h przed wydarzeniem |
| `/events/api/v1/reviews/` (+ `{id}/`) | CRUD | dodanie: posiadacz biletu, edycja: autor | recenzje (`?event=<id>`), jedna na wydarzenie |
| `/events/api/v1/summary/` | GET | każdy | statystyki platformy (`APIView` + agregacje) |
| `/events/api/cbv/events/` (+ `{id}/`) | CRUD | jak wyżej | porównawcze widoki generyczne `generics.*` |

Wyniki testów bezpieczeństwa (kody 200/400/401/403/404/405): [docs/permissions_matrix.md](docs/permissions_matrix.md).

### Filtrowanie, wyszukiwanie i paginacja (Lab 9)

Parametry listy `GET /events/api/v1/events/` (można je łączyć):

| Parametr | Przykład | Opis |
|---|---|---|
| `min_price`, `max_price` | `?min_price=50&max_price=150` | przedział cenowy |
| `date_from`, `date_to` | `?date_from=2026-12-01T00:00:00Z` | przedział dat |
| `category`, `category_slug`, `tag` | `?category_slug=warsztaty&tag=python` | kategoria i tag |
| `is_free` | `?is_free=true` | tylko bezpłatne |
| `has_available_seats` | `?has_available_seats=true` | tylko z wolnymi miejscami |
| `min_rating` | `?min_rating=4` | minimalna średnia ocena z recenzji |
| `search` | `?search=django` | wyszukiwanie w tytule, opisie, miejscu i tagach |
| `ordering` | `?ordering=-price` | sortowanie po `date`, `price`, `created_at`, `capacity` |
| `page`, `page_size` | `?page=2&page_size=20` | paginacja (domyślnie 10, maks. 50) |

## Dokumentacja API i testy (Lab 9)

- Swagger UI: <http://127.0.0.1:8000/api/docs/> (przycisk **Authorize** → wklej token `access`), Redoc: `/api/redoc/`.
- Statyczny kontrakt OpenAPI: [schema.yml](schema.yml) (generowany poleceniem niżej).
- Testy automatyczne: [events/tests/test_api.py](events/tests/test_api.py) – 11 testów `APITestCase`
  (statusy 200, 201, 400, 401, 403, 404, 409, filtry, rezerwacja, recenzje, anulowanie, raport, zmiana terminu).

## Przydatne polecenia

```powershell
python -m events.orm_queries              # zapytania QuerySet z Lab 2
python manage.py serializer_shell_test    # generuje events/docs/serializer_shell_test.md (Lab 4)
python manage.py seed_demo                # dane demo (Lab 2, 5, 7, 8)
python manage.py test events.tests        # testy automatyczne (Lab 9)
python manage.py spectacular --file schema.yml   # kontrakt OpenAPI (Lab 9)
```

## Zrzuty ekranu

### Strona WWW (szablony MVT, Lab 3)

Lista wydarzeń z wyszukiwarką i menu kategorii:

![Lista wydarzeń](docs/screenshots/01_lista_wydarzen.png)

Szczegóły wydarzenia z sekcją „Podobne wydarzenia”:

![Szczegóły wydarzenia](docs/screenshots/02_szczegoly_wydarzenia.png)

Wydarzenia przefiltrowane po kategorii (aktywna kategoria wyróżniona):

![Kategoria](docs/screenshots/03_kategoria.png)

### REST API v1 (DRF Browsable API, Lab 6–9)

`GET /events/api/v1/` – API Root wygenerowany przez `DefaultRouter`:

![API Root](docs/screenshots/04_api_root.png)

`GET /events/api/v1/events/?page_size=3` – paginowana lista wydarzeń (`EventListSerializer`: `short_description`, `tags_count`, `is_free`):

![API – lista wydarzeń](docs/screenshots/05_api_lista_wydarzen.png)

`GET /events/api/v1/events/1/` – szczegóły wydarzenia (`EventModelSerializer`: `tags_details`, `days_until_event`):

![API – szczegóły wydarzenia](docs/screenshots/06_api_szczegoly_wydarzenia.png)

`GET /events/api/v1/tags/1/events/` – akcja `@action`: wydarzenia z tagiem `python`:

![API – wydarzenia tagu](docs/screenshots/07_api_wydarzenia_tagu.png)

`GET /events/api/v1/summary/` – statystyki platformy (`APIView`):

![API – statystyki](docs/screenshots/08_api_statystyki.png)

`GET /events/api/v1/reviews/` – recenzje wydarzeń:

![API – recenzje](docs/screenshots/09_api_recenzje.png)

### Dokumentacja OpenAPI (Swagger UI, Lab 9)

`/api/docs/` – interaktywna dokumentacja wygenerowana przez `drf-spectacular`:

![Swagger UI](docs/screenshots/10_swagger_ui.png)
