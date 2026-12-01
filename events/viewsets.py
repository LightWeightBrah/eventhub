"""Lab 6-9: docelowe REST API oparte na ModelViewSet + DefaultRouter, z uprawnieniami."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .filters import EventFilter
from .models import Category, Event, EventReview, Tag, Ticket
from .pagination import StandardResultsSetPagination
from .permissions import (
    HasConfirmedTicketForEvent,
    IsAdminOrReadOnly,
    IsEventOrganizer,
    IsOrganizerOrReadOnly,
    IsReviewAuthorOrReadOnly,
    IsTicketOwnerOrEventOrganizer,
)
from .serializers import (
    BookingResponseSerializer,
    CategorySerializer,
    EventListSerializer,
    EventModelSerializer,
    EventReviewSerializer,
    EventStatsSerializer,
    ErrorSerializer,
    RescheduleEventSerializer,
    RescheduleResponseSerializer,
    TagSerializer,
    TicketSerializer,
)

ACTIVE_TICKET_STATUSES = ['reserved', 'confirmed', 'used']


class CategoryViewSet(viewsets.ModelViewSet):
    """Kompletny zestaw operacji CRUD dla kategorii wydarzeń."""
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]  # Lab 8

    def destroy(self, request, *args, **kwargs):
        """Blokada usunięcia kategorii, która posiada przypisane wydarzenia."""
        category = self.get_object()
        if category.events.exists():
            return Response(
                {"error": "Nie można usunąć kategorii, do której są przypisane wydarzenia."},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().destroy(request, *args, **kwargs)

    # GET /events/api/v1/categories/{id}/events/
    @action(detail=True, methods=['get'])
    def events(self, request, pk=None):
        """Opublikowane wydarzenia przypisane do danej kategorii."""
        category = self.get_object()
        events = (
            category.events.filter(is_published=True)
            .select_related('category', 'organizer')
            .prefetch_related('tags')
        )
        serializer = EventListSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class TagViewSet(viewsets.ModelViewSet):
    """Lab 6, zadanie 1: CRUD tagów + wydarzenia oznaczone danym tagiem."""
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    permission_classes = [IsAdminOrReadOnly]  # Lab 8

    # GET /events/api/v1/tags/{id}/events/
    @action(detail=True, methods=['get'])
    def events(self, request, pk=None):
        """Opublikowane wydarzenia posiadające dany tag."""
        tag = self.get_object()
        events = (
            tag.events.filter(is_published=True)
            .select_related('category', 'organizer')
            .prefetch_related('tags')
        )
        serializer = EventListSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class EventViewSet(viewsets.ModelViewSet):
    """CRUD wydarzeń z dynamicznym wyborem serializatora i akcjami biznesowymi."""
    # Lab 9: paginacja, filtrowanie zakresowe, wyszukiwanie i sortowanie
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = EventFilter
    search_fields = ['title', 'description', 'location', 'tags__name']
    ordering_fields = ['date', 'price', 'created_at', 'capacity']
    ordering = ['date']

    def get_queryset(self):
        """
        Lab 8: widoczność wydarzeń zależna od roli użytkownika.
        Gość widzi opublikowane, zalogowany - opublikowane i własne szkice, admin - wszystko.
        """
        # distinct() - filtr po tagach (M2M) nie powiela wydarzeń
        base_qs = Event.objects.select_related('category', 'organizer').prefetch_related('tags').distinct()
        user = self.request.user

        if user.is_authenticated and user.is_staff:
            return base_qs.all()
        if user.is_authenticated:
            return base_qs.filter(Q(is_published=True) | Q(organizer=user))
        return base_qs.filter(is_published=True)

    def get_permissions(self):
        """Lab 8: dynamiczny dobór uprawnień na podstawie akcji (self.action)."""
        if self.action in ['list', 'retrieve', 'upcoming', 'free_events']:
            permission_classes = [permissions.AllowAny]
        elif self.action in ['create', 'my_organized', 'book']:
            permission_classes = [permissions.IsAuthenticated]
        elif self.action == 'stats':
            # Raport (GET) widzi tylko organizator - IsOrganizerOrReadOnly przepuściłby każdy GET
            permission_classes = [permissions.IsAuthenticated, IsEventOrganizer]
        else:
            # update, partial_update, destroy, publish_toggle, duplicate, manage_tags, reschedule
            permission_classes = [permissions.IsAuthenticated, IsOrganizerOrReadOnly]
        return [permission() for permission in permission_classes]

    def get_serializer_class(self):
        """Lekki serializator dla kolekcji, pełny dla szczegółów i zapisu."""
        if self.action in ['list', 'upcoming', 'free_events']:
            return EventListSerializer
        return EventModelSerializer

    def perform_create(self, serializer):
        """Lab 7: organizatorem nowego wydarzenia jest zalogowany użytkownik."""
        serializer.save(organizer=self.request.user)

    # GET /events/api/v1/events/upcoming/
    @action(detail=False, methods=['get'])
    def upcoming(self, request):
        """Opublikowane wydarzenia, które odbędą się w przyszłości."""
        upcoming_events = self.get_queryset().filter(
            is_published=True,
            date__gte=timezone.now()
        ).order_by('date')
        serializer = self.get_serializer(upcoming_events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # Lab 6, zadanie 3: GET /events/api/v1/events/free_events/
    @action(detail=False, methods=['get'])
    def free_events(self, request):
        """Opublikowane, bezpłatne wydarzenia."""
        events = self.get_queryset().filter(is_published=True, price=0)
        serializer = self.get_serializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # POST /events/api/v1/events/{id}/publish_toggle/
    @action(detail=True, methods=['post'])
    def publish_toggle(self, request, pk=None):
        """Przełącza status publikacji wydarzenia (is_published)."""
        event = self.get_object()
        event.is_published = not event.is_published
        event.save(update_fields=['is_published', 'updated_at'])
        status_text = "opublikowane" if event.is_published else "ukryte"
        return Response({
            "message": f"Wydarzenie '{event.title}' zostało {status_text}.",
            "is_published": event.is_published
        }, status=status.HTTP_200_OK)

    # Lab 6, zadanie 2: POST/DELETE /events/api/v1/events/{id}/manage-tags/
    @action(detail=True, methods=['post', 'delete'], url_path='manage-tags')
    def manage_tags(self, request, pk=None):
        """Dopina (POST) lub odpina (DELETE) pojedynczy tag od wydarzenia."""
        event = self.get_object()
        tag_id = request.data.get('tag_id')
        if tag_id is None:
            return Response({"error": "Pole 'tag_id' jest wymagane."}, status=status.HTTP_400_BAD_REQUEST)
        tag = get_object_or_404(Tag, pk=tag_id)

        if request.method == 'POST':
            event.tags.add(tag)
        else:
            event.tags.remove(tag)
        return Response(TagSerializer(event.tags.all(), many=True).data, status=status.HTTP_200_OK)

    # Lab 6, zadanie 3: POST /events/api/v1/events/{id}/duplicate/
    @action(detail=True, methods=['post'])
    def duplicate(self, request, pk=None):
        """Tworzy kopię wydarzenia jako nieopublikowany szkic na kolejny tydzień."""
        original = self.get_object()
        new_event = Event.objects.create(
            title=f"{original.title} (Kopia)",
            slug=f"{original.slug}-kopia-{int(timezone.now().timestamp())}",
            category=original.category,
            organizer=request.user,  # Lab 7: organizatorem kopii jest wywołujący
            description=original.description,
            location=original.location,
            date=original.date + timedelta(days=7),
            capacity=original.capacity,
            price=original.price,
            is_published=False,
        )
        new_event.tags.set(original.tags.all())
        return Response(EventModelSerializer(new_event).data, status=status.HTTP_201_CREATED)

    # Lab 7, zadanie 3: GET /events/api/v1/events/my_organized/[?is_published=false]
    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated])
    def my_organized(self, request):
        """Wszystkie wydarzenia zalogowanego organizatora (opublikowane i szkice), od najnowszych."""
        events = (
            Event.objects.filter(organizer=request.user)
            .select_related('category', 'organizer')
            .prefetch_related('tags')
            .order_by('-date')
        )
        is_published = request.query_params.get('is_published')
        if is_published is not None:
            events = events.filter(is_published=is_published.lower() == 'true')
        # Pełny serializator - zawiera pole is_published, więc widać, co jest szkicem
        serializer = EventModelSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    # --- Lab 9 ---

    # POST /events/api/v1/events/{id}/book/
    @extend_schema(
        summary="Rezerwacja biletu (transakcyjna)",
        description=(
            "Rezerwuje bilet dla zalogowanego użytkownika w transakcji z blokadą wiersza "
            "(`select_for_update`), co chroni przed sprzedażą większej liczby biletów niż miejsc."
        ),
        request=None,
        responses={
            201: BookingResponseSerializer,
            400: OpenApiResponse(ErrorSerializer, description="Wydarzenie nieopublikowane lub masz już aktywny bilet."),
            401: OpenApiResponse(description="Brak tokena JWT."),
            404: OpenApiResponse(description="Wydarzenie nie istnieje lub jest niewidoczne."),
            409: OpenApiResponse(ErrorSerializer, description="Brak wolnych miejsc (pula wyprzedana)."),
        },
    )
    @action(detail=True, methods=['post'])
    def book(self, request, pk=None):
        """Transakcyjna rezerwacja biletu zabezpieczona przed overbookingiem."""
        with transaction.atomic():
            # Blokujemy wiersz wydarzenia w bazie na czas trwania transakcji
            event = Event.objects.select_for_update().get(pk=self.get_object().pk)

            if not event.is_published:
                return Response(
                    {"error": "Nie można zarezerwować biletu na nieopublikowane wydarzenie."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            existing_ticket = Ticket.objects.filter(event=event, user=request.user).first()
            if existing_ticket and existing_ticket.status in ACTIVE_TICKET_STATUSES:
                return Response(
                    {"error": "Posiadasz już aktywny bilet na to wydarzenie."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            active_tickets_count = event.tickets.filter(status__in=ACTIVE_TICKET_STATUSES).count()
            if active_tickets_count >= event.capacity:
                return Response(
                    {"error": "Brak wolnych miejsc na to wydarzenie (pula wyprzedana)."},
                    status=status.HTTP_409_CONFLICT
                )

            # Anulowany wcześniej bilet reaktywujemy, w przeciwnym razie tworzymy nowy
            if existing_ticket and existing_ticket.status == 'cancelled':
                existing_ticket.status = 'confirmed'
                existing_ticket.save(update_fields=['status'])
                ticket = existing_ticket
            else:
                ticket = Ticket.objects.create(event=event, user=request.user, status='confirmed')

        return Response(
            {"message": "Rezerwacja zakończona sukcesem!", "ticket": TicketSerializer(ticket).data},
            status=status.HTTP_201_CREATED
        )

    # GET /events/api/v1/events/{id}/stats/
    @extend_schema(
        summary="Raport sprzedaży i frekwencji wydarzenia",
        description="Agregacje ORM (`Count`, `Avg`) biletów i recenzji. Dostępne tylko dla organizatora.",
        responses={
            200: EventStatsSerializer,
            401: OpenApiResponse(description="Brak tokena JWT."),
            403: OpenApiResponse(description="Nie jesteś organizatorem wydarzenia."),
            404: OpenApiResponse(description="Wydarzenie nie istnieje lub jest niewidoczne."),
        },
    )
    @action(detail=True, methods=['get'])
    def stats(self, request, pk=None):
        """Raport sprzedaży, frekwencji na wejściu (check-in) oraz ocen wydarzenia."""
        event = self.get_object()

        ticket_metrics = event.tickets.aggregate(
            active_count=Count('id', filter=Q(status__in=['confirmed', 'used'])),
            checked_in_count=Count('id', filter=Q(status='used')),
            cancelled_count=Count('id', filter=Q(status='cancelled')),
        )
        review_metrics = event.reviews.aggregate(
            average_rating=Avg('rating'),
            reviews_count=Count('id')
        )

        tickets_sold = ticket_metrics['active_count']
        total_revenue = tickets_sold * event.price
        occupancy_rate = round((tickets_sold / event.capacity) * 100, 2) if event.capacity > 0 else 0.0
        average_rating = review_metrics['average_rating']

        return Response({
            "event_id": event.id,
            "title": event.title,
            "capacity": event.capacity,
            "tickets_sold": tickets_sold,
            "checked_in_attendees": ticket_metrics['checked_in_count'],
            "cancelled_tickets": ticket_metrics['cancelled_count'],
            "available_seats": max(0, event.capacity - tickets_sold),
            "occupancy_rate_percent": occupancy_rate,
            "total_revenue_pln": float(total_revenue),
            "reviews_count": review_metrics['reviews_count'],
            "average_rating": round(average_rating, 2) if average_rating else None,
        }, status=status.HTTP_200_OK)

    # Lab 9, zadanie 2: POST /events/api/v1/events/{id}/reschedule/
    @extend_schema(
        summary="Zmiana terminu wydarzenia (transakcyjna)",
        description="Przenosi wydarzenie na nowy termin w przyszłości i zwraca liczbę uczestników z aktywnym biletem.",
        request=RescheduleEventSerializer,
        responses={
            200: RescheduleResponseSerializer,
            400: OpenApiResponse(description="Niepoprawny format daty lub data z przeszłości."),
            401: OpenApiResponse(description="Brak tokena JWT."),
            403: OpenApiResponse(description="Nie jesteś organizatorem wydarzenia."),
        },
    )
    @action(detail=True, methods=['post'])
    def reschedule(self, request, pk=None):
        """Organizator przenosi wydarzenie na nowy termin."""
        event = self.get_object()
        serializer = RescheduleEventSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_date = serializer.validated_data['new_date']

        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event.pk)
            old_date = event.date
            event.date = new_date
            event.save(update_fields=['date', 'updated_at'])
            affected_tickets = event.tickets.filter(status='confirmed').count()

        return Response({
            "message": f"Termin wydarzenia '{event.title}' został zmieniony.",
            "old_date": old_date,
            "new_date": event.date,
            "affected_participants_count": affected_tickets,
        }, status=status.HTTP_200_OK)


class TicketViewSet(viewsets.ModelViewSet):
    """
    Lab 7-8: bilety. Uczestnik widzi swoje bilety, organizator - bilety na swoje wydarzenia.
    """
    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated, IsTicketOwnerOrEventOrganizer]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            # Generowanie schematu OpenAPI odbywa się bez zalogowanego użytkownika
            return Ticket.objects.none()
        user = self.request.user
        base_qs = Ticket.objects.select_related('event', 'event__organizer', 'user')
        if user.is_staff:
            return base_qs.all()
        return base_qs.filter(Q(user=user) | Q(event__organizer=user))

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    # Lab 8, zadanie 4: bilety się anuluje, a nie usuwa
    def destroy(self, request, *args, **kwargs):
        return Response(
            {"error": "Fizyczne usuwanie biletów jest zablokowane. Użyj akcji /cancel/."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED
        )

    # Lab 8, zadanie 3: POST /events/api/v1/tickets/{id}/check_in/
    @extend_schema(
        summary="Weryfikacja biletu na wejściu (check-in)",
        description="Organizator wydarzenia zmienia status biletu z `confirmed` na `used`.",
        request=None,
        responses={
            200: TicketSerializer,
            400: OpenApiResponse(ErrorSerializer, description="Bilet wykorzystany, anulowany lub niepotwierdzony."),
            401: OpenApiResponse(description="Brak tokena JWT."),
            403: OpenApiResponse(ErrorSerializer, description="Tylko organizator wydarzenia może skasować bilet."),
        },
    )
    @action(detail=True, methods=['post'])
    def check_in(self, request, pk=None):
        """Organizator kasuje bilet na wejściu (confirmed -> used)."""
        ticket = self.get_object()
        if not (ticket.event.organizer == request.user or request.user.is_staff):
            return Response(
                {"error": "Tylko organizator wydarzenia może zweryfikować bilet na wejściu."},
                status=status.HTTP_403_FORBIDDEN
            )
        if ticket.status == 'used':
            return Response({"error": "Bilet został już wykorzystany na wejściu."},
                            status=status.HTTP_400_BAD_REQUEST)
        if ticket.status == 'cancelled':
            return Response({"error": "Bilet został anulowany i nie uprawnia do wejścia."},
                            status=status.HTTP_400_BAD_REQUEST)
        if ticket.status != 'confirmed':
            return Response({"error": "Bilet nie jest opłacony i potwierdzony."},
                            status=status.HTTP_400_BAD_REQUEST)
        ticket.status = 'used'
        ticket.save(update_fields=['status'])
        return Response(self.get_serializer(ticket).data, status=status.HTTP_200_OK)

    # Lab 8, zadanie 4: POST /events/api/v1/tickets/{id}/cancel/
    @extend_schema(
        summary="Anulowanie biletu",
        description="Właściciel anuluje bilet najpóźniej 24 godziny przed rozpoczęciem wydarzenia.",
        request=None,
        responses={
            200: TicketSerializer,
            400: OpenApiResponse(ErrorSerializer, description="Mniej niż 24h do wydarzenia lub bilet już nieaktywny."),
            401: OpenApiResponse(description="Brak tokena JWT."),
            403: OpenApiResponse(ErrorSerializer, description="Tylko właściciel biletu może go anulować."),
        },
    )
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Właściciel anuluje bilet najpóźniej 24h przed rozpoczęciem wydarzenia."""
        ticket = self.get_object()
        if not (ticket.user == request.user or request.user.is_staff):
            return Response({"error": "Tylko właściciel biletu może go anulować."},
                            status=status.HTTP_403_FORBIDDEN)
        if ticket.status in ('cancelled', 'used'):
            return Response({"error": "Tego biletu nie można już anulować."},
                            status=status.HTTP_400_BAD_REQUEST)
        if ticket.event.date <= timezone.now() + timedelta(hours=24):
            return Response(
                {"error": "Nie można anulować biletu na mniej niż 24 godziny przed rozpoczęciem wydarzenia."},
                status=status.HTTP_400_BAD_REQUEST
            )
        ticket.status = 'cancelled'
        ticket.save(update_fields=['status'])
        return Response(self.get_serializer(ticket).data, status=status.HTTP_200_OK)


class EventReviewViewSet(viewsets.ModelViewSet):
    """Lab 8, zadanie 1 i 2: recenzje wydarzeń (filtr ?event=<id>)."""
    serializer_class = EventReviewSerializer
    permission_classes = [
        permissions.IsAuthenticatedOrReadOnly,
        HasConfirmedTicketForEvent,
        IsReviewAuthorOrReadOnly,
    ]

    def get_queryset(self):
        qs = EventReview.objects.select_related('event', 'user')
        event_id = self.request.query_params.get('event')
        if event_id:
            qs = qs.filter(event_id=event_id)
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
