# Macierz uprawnień – EventHub REST API (Lab 8)

Wyniki testów bezpieczeństwa API na danych demo z `python manage.py seed_demo`.
Konta: `adam_organizator` (organizator wydarzeń i szkicu), `ewa_uczestnik` (uczestniczka z biletami), anonim = brak tokena.
Uwierzytelnianie nagłówkiem `Authorization: Bearer <access>` z `POST /api/token/`.

| # | Scenariusz testowy | Metoda i URL | Użytkownik | Oczekiwany kod | Otrzymany kod | Wynik |
|---|---|---|---|:---:|:---:|:---:|
| 1 | Lista opublikowanych wydarzeń | `GET /events/api/v1/events/` | anonim | **200** | 200 | ✅ |
| 2 | Tworzenie wydarzenia bez logowania | `POST /events/api/v1/events/` | anonim | **401** | 401 | ✅ |
| 3 | Nowa kategoria przez zwykłego usera | `POST /events/api/v1/categories/` | adam_organizator | **403** | 403 | ✅ |
| 4 | Edycja wydarzenia Adama przez Ewę | `PATCH /events/api/v1/events/{id}/` | ewa_uczestnik | **403** | 403 | ✅ |
| 5 | Przełączenie publikacji przez Adama | `POST /events/api/v1/events/{id}/publish_toggle/` | adam_organizator | **200** | 200 | ✅ |
| 6 | Podgląd szkicu Adama przez Ewę | `GET /events/api/v1/events/{id}/` | ewa_uczestnik | **404** | 404 | ✅ |
| 7 | Podgląd własnego szkicu przez Adama | `GET /events/api/v1/events/{id}/` | adam_organizator | **200** | 200 | ✅ |
| 8 | Podgląd szkicu przez anonima | `GET /events/api/v1/events/{id}/` | anonim | **404** | 404 | ✅ |
| 9 | Usunięcie wydarzenia Adama przez Ewę | `DELETE /events/api/v1/events/{id}/` | ewa_uczestnik | **403** | 403 | ✅ |
| 10 | Duplikat wydarzenia Adama przez Ewę | `POST /events/api/v1/events/{id}/duplicate/` | ewa_uczestnik | **403** | 403 | ✅ |
| 11 | Edycja przez generyczny widok CBV (Ewa) | `PATCH /events/api/cbv/events/{id}/` | ewa_uczestnik | **403** | 403 | ✅ |
| 12 | Nowy tag przez zwykłego usera | `POST /events/api/v1/tags/` | ewa_uczestnik | **403** | 403 | ✅ |
| 13 | Lista biletów bez logowania | `GET /events/api/v1/tickets/` | anonim | **401** | 401 | ✅ |
| 14 | Lista recenzji (anonim) | `GET /events/api/v1/reviews/?event=5` | anonim | **200** | 200 | ✅ |
| 15 | Recenzja bez biletu (Adam) | `POST /events/api/v1/reviews/` | adam_organizator | **403** | 403 | ✅ |
| 16 | Druga recenzja tego samego wydarzenia (Ewa) | `POST /events/api/v1/reviews/` | ewa_uczestnik | **400** | 400 | ✅ |
| 17 | Edycja recenzji Ewy przez Adama | `PATCH /events/api/v1/reviews/{id}/` | adam_organizator | **403** | 403 | ✅ |
| 18 | Edycja własnej recenzji (Ewa) | `PATCH /events/api/v1/reviews/{id}/` | ewa_uczestnik | **200** | 200 | ✅ |
| 19 | Recenzja z potwierdzonym biletem (Ewa) | `POST /events/api/v1/reviews/` | ewa_uczestnik | **201** | 201 | ✅ |
| 20 | Check-in przez właściciela biletu (Ewa) | `POST /events/api/v1/tickets/{id}/check_in/` | ewa_uczestnik | **403** | 403 | ✅ |
| 21 | Check-in przez organizatora (Adam) | `POST /events/api/v1/tickets/{id}/check_in/` | adam_organizator | **200** | 200 | ✅ |
| 22 | Ponowny check-in tego samego biletu | `POST /events/api/v1/tickets/{id}/check_in/` | adam_organizator | **400** | 400 | ✅ |
| 23 | Anulowanie wykorzystanego biletu | `POST /events/api/v1/tickets/{id}/cancel/` | ewa_uczestnik | **400** | 400 | ✅ |
| 24 | Usunięcie biletu (DELETE) | `DELETE /events/api/v1/tickets/{id}/` | ewa_uczestnik | **405** | 405 | ✅ |
| 25 | Anulowanie biletu Ewy przez Adama | `POST /events/api/v1/tickets/{id}/cancel/` | adam_organizator | **403** | 403 | ✅ |
| 26 | Anulowanie biletu (>24h przed) | `POST /events/api/v1/tickets/{id}/cancel/` | ewa_uczestnik | **200** | 200 | ✅ |
| 27 | Check-in anulowanego biletu | `POST /events/api/v1/tickets/{id}/check_in/` | adam_organizator | **400** | 400 | ✅ |
| 28 | Anulowanie biletu (<24h przed) | `POST /events/api/v1/tickets/{id}/cancel/` | ewa_uczestnik | **400** | 400 | ✅ |

Wynik: **28/28** scenariuszy zgodnych z oczekiwaniami.

## Legenda kodów

- **200 OK / 201 Created** – operacja dozwolona i wykonana.
- **400 Bad Request** – użytkownik ma uprawnienia, ale stan zasobu na to nie pozwala (np. bilet już wykorzystany, mniej niż 24h do wydarzenia, druga recenzja).
- **401 Unauthorized** – brak tokena JWT (nieznana tożsamość).
- **403 Forbidden** – użytkownik zalogowany, ale bez uprawnień do zasobu (`BasePermission`).
- **404 Not Found** – zasób ukryty przed użytkownikiem przez `get_queryset()` (np. cudzy szkic).
- **405 Method Not Allowed** – operacja zablokowana (fizyczne usuwanie biletów).
