"""Lab 9: testy integracyjne REST API EventHub (APITestCase)."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from events.models import Category, Event, EventReview, Tag, Ticket


class EventHubAPITestCase(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='organizer', password='SafePassword123!')
        self.attendee = User.objects.create_user(username='attendee', password='SafePassword123!')

        self.category = Category.objects.create(name="Technologia", slug="technologia")
        self.tag = Tag.objects.create(name="Python", slug="python")

        self.event = Event.objects.create(
            title="Warsztaty Django 6",
            slug="warsztaty-django-6",
            category=self.category,
            organizer=self.organizer,
            description="Intensywny warsztat architektury backendowej w Pythonie.",
            location="Olsztyn, ul. Słoneczna 54",
            date=timezone.now() + timedelta(days=7),
            capacity=2,
            price=Decimal('100.00'),
            is_published=True
        )
        self.event.tags.add(self.tag)

    # --- Testy z instrukcji (Krok 4) ---

    def test_get_event_list_anonymous(self):
        """Użytkownik niezalogowany otrzymuje paginowaną listę opublikowanych wydarzeń (200 OK)."""
        response = self.client.get('/events/api/v1/events/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], "Warsztaty Django 6")

    def test_create_event_unauthorized(self):
        """Próba utworzenia wydarzenia bez tokena JWT kończy się błędem 401 Unauthorized."""
        payload = {
            "title": "Nieautoryzowany Meetup",
            "slug": "nieautoryzowany-meetup",
            "category": self.category.id,
            "description": "Szczegółowy opis wydarzenia powyzej dwudziestu znakow.",
            "location": "Warszawa",
            "date": (timezone.now() + timedelta(days=5)).isoformat(),
            "capacity": 20,
            "price": "0.00"
        }
        response = self.client.post('/events/api/v1/events/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_book_ticket_flow_and_overbooking_protection(self):
        """Pełny proces rezerwacji biletu oraz blokada overbookingu (409 Conflict)."""
        book_url = f'/events/api/v1/events/{self.event.id}/book/'

        # 1. Pierwszy uczestnik rezerwuje miejsce (201 Created)
        self.client.force_authenticate(user=self.attendee)
        res1 = self.client.post(book_url)
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # 2. Ponowna próba rezerwacji przez tę samą osobę jest blokowana (400 Bad Request)
        res2 = self.client.post(book_url)
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)

        # 3. Drugi uczestnik rezerwuje ostatnie, 2. miejsce (201 Created)
        user2 = User.objects.create_user(username='user2', password='SafePassword123!')
        self.client.force_authenticate(user=user2)
        res3 = self.client.post(book_url)
        self.assertEqual(res3.status_code, status.HTTP_201_CREATED)

        # 4. Trzeci uczestnik odbija się od wyprzedanej puli miejsc (409 Conflict)
        user3 = User.objects.create_user(username='user3', password='SafePassword123!')
        self.client.force_authenticate(user=user3)
        res4 = self.client.post(book_url)
        self.assertEqual(res4.status_code, status.HTTP_409_CONFLICT)

    # --- Zadanie 4: cztery nowe testy ---

    def test_update_event_by_non_organizer_returns_403(self):
        """Uczestnik nie może zmienić ceny cudzego wydarzenia (403), a cena w bazie zostaje bez zmian."""
        self.client.force_authenticate(user=self.attendee)
        response = self.client.patch(
            f'/events/api/v1/events/{self.event.id}/', {"price": "1.00"}, format='json'
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.event.refresh_from_db()
        self.assertEqual(self.event.price, Decimal('100.00'))

    def test_filter_events_by_price_range_and_available_seats(self):
        """Filtry ?min_price, ?max_price i ?has_available_seats zwracają właściwe wydarzenia."""
        sold_out = Event.objects.create(
            title="Wyprzedany Meetup",
            slug="wyprzedany-meetup",
            category=self.category,
            organizer=self.organizer,
            description="Kameralne spotkanie, na które nie ma już miejsc.",
            location="Olsztyn, sala 2",
            date=timezone.now() + timedelta(days=3),
            capacity=1,
            price=Decimal('80.00'),
            is_published=True
        )
        Ticket.objects.create(event=sold_out, user=self.attendee, status='confirmed')
        Event.objects.create(
            title="Droga Konferencja",
            slug="droga-konferencja",
            category=self.category,
            organizer=self.organizer,
            description="Konferencja premium z cateringiem i warsztatami.",
            location="Warszawa, Expo",
            date=timezone.now() + timedelta(days=20),
            capacity=100,
            price=Decimal('500.00'),
            is_published=True
        )

        response = self.client.get(
            '/events/api/v1/events/?min_price=50&max_price=150&has_available_seats=true'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        slugs = [event['slug'] for event in response.data['results']]
        self.assertEqual(slugs, ['warsztaty-django-6'])

        # Ten sam przedział cenowy, ale tylko wyprzedane
        response = self.client.get(
            '/events/api/v1/events/?min_price=50&max_price=150&has_available_seats=false'
        )
        slugs = [event['slug'] for event in response.data['results']]
        self.assertEqual(slugs, ['wyprzedany-meetup'])

    def test_review_event_requires_confirmed_ticket(self):
        """Bez biletu recenzja zwraca 403, a po rezerwacji przez /book/ - 201."""
        self.client.force_authenticate(user=self.attendee)
        payload = {"event": self.event.id, "rating": 5, "comment": "Świetne warsztaty!"}

        response = self.client.post('/events/api/v1/reviews/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        book = self.client.post(f'/events/api/v1/events/{self.event.id}/book/')
        self.assertEqual(book.status_code, status.HTTP_201_CREATED)

        response = self.client.post('/events/api/v1/reviews/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(EventReview.objects.filter(event=self.event, user=self.attendee).exists())

    def test_cancel_ticket_less_than_24h_before_event_fails(self):
        """Anulowanie biletu na mniej niż 24h przed wydarzeniem zwraca 400, a bilet zostaje 'confirmed'."""
        soon = Event.objects.create(
            title="Meetup za 12 godzin",
            slug="meetup-za-12-godzin",
            category=self.category,
            organizer=self.organizer,
            description="Spotkanie, które zaczyna się już niedługo.",
            location="Olsztyn, sala 3",
            date=timezone.now() + timedelta(hours=12),
            capacity=10,
            price=Decimal('0.00'),
            is_published=True
        )
        self.client.force_authenticate(user=self.attendee)
        book = self.client.post(f'/events/api/v1/events/{soon.id}/book/')
        self.assertEqual(book.status_code, status.HTTP_201_CREATED)
        ticket_id = book.data['ticket']['id']

        response = self.client.post(f'/events/api/v1/tickets/{ticket_id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Ticket.objects.get(pk=ticket_id).status, 'confirmed')

    # --- Dodatkowe testy: reschedule, stats, uprawnienia ---

    def test_reschedule_event_by_organizer(self):
        """Organizator przenosi wydarzenie; data z przeszłości zwraca 400, a obcy użytkownik 403."""
        url = f'/events/api/v1/events/{self.event.id}/reschedule/'
        Ticket.objects.create(event=self.event, user=self.attendee, status='confirmed')
        new_date = timezone.now() + timedelta(days=30)

        self.client.force_authenticate(user=self.attendee)
        response = self.client.post(url, {"new_date": new_date.isoformat()}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.organizer)
        past = timezone.now() - timedelta(days=1)
        response = self.client.post(url, {"new_date": past.isoformat()}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.client.post(url, {"new_date": new_date.isoformat()}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['affected_participants_count'], 1)
        self.event.refresh_from_db()
        self.assertEqual(self.event.date, new_date)

    def test_stats_visible_only_to_organizer(self):
        """Raport /stats/ widzi tylko organizator; liczby biletów i przychodu się zgadzają."""
        Ticket.objects.create(event=self.event, user=self.attendee, status='used')
        url = f'/events/api/v1/events/{self.event.id}/stats/'

        self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.attendee)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.organizer)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['tickets_sold'], 1)
        self.assertEqual(response.data['checked_in_attendees'], 1)
        self.assertEqual(response.data['available_seats'], 1)
        self.assertEqual(response.data['occupancy_rate_percent'], 50.0)
        self.assertEqual(response.data['total_revenue_pln'], 100.0)

    def test_draft_event_hidden_from_other_users(self):
        """Szkic wydarzenia zwraca 404 dla innych użytkowników i 200 dla organizatora."""
        self.event.is_published = False
        self.event.save()
        url = f'/events/api/v1/events/{self.event.id}/'

        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.attendee)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.organizer)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

    def test_search_and_tag_filter(self):
        """Wyszukiwanie ?search= i filtr ?tag= działają bez duplikatów."""
        response = self.client.get('/events/api/v1/events/?search=django')
        self.assertEqual(response.data['count'], 1)
        response = self.client.get('/events/api/v1/events/?tag=python')
        self.assertEqual(response.data['count'], 1)
        response = self.client.get('/events/api/v1/events/?search=nieistniejace')
        self.assertEqual(response.data['count'], 0)
