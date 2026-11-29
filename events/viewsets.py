"""Lab 6-8: docelowe REST API oparte na ModelViewSet + DefaultRouter, z uprawnieniami."""
from datetime import timedelta

from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Category, Event, EventReview, Tag, Ticket
from .permissions import (
    HasConfirmedTicketForEvent,
    IsAdminOrReadOnly,
    IsOrganizerOrReadOnly,
    IsReviewAuthorOrReadOnly,
    IsTicketOwnerOrEventOrganizer,
)
from .serializers import (
    CategorySerializer,
    EventListSerializer,
    EventModelSerializer,
    EventReviewSerializer,
    TagSerializer,
    TicketSerializer,
)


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
    def get_queryset(self):
        """
        Lab 8: widoczność wydarzeń zależna od roli użytkownika.
        Gość widzi opublikowane, zalogowany - opublikowane i własne szkice, admin - wszystko.
        """
        base_qs = Event.objects.select_related('category', 'organizer').prefetch_related('tags')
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
        elif self.action in ['create', 'my_organized']:
            permission_classes = [permissions.IsAuthenticated]
        else:
            # update, partial_update, destroy, publish_toggle, duplicate, manage_tags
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
        events = Event.objects.filter(organizer=request.user)             .select_related('category', 'organizer').prefetch_related('tags').order_by('-date')
        is_published = request.query_params.get('is_published')
        if is_published is not None:
            events = events.filter(is_published=is_published.lower() == 'true')
        # Pełny serializator - zawiera pole is_published, więc widać, co jest szkicem
        serializer = EventModelSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class TicketViewSet(viewsets.ModelViewSet):
    """
    Lab 7-8: bilety. Uczestnik widzi swoje bilety, organizator - bilety na swoje wydarzenia.
    """
    serializer_class = TicketSerializer
    permission_classes = [permissions.IsAuthenticated, IsTicketOwnerOrEventOrganizer]

    def get_queryset(self):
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
