"""Lab 6: widoki klasowe DRF – APIView oraz widoki generyczne (generics.*)."""
from django.contrib.auth.models import User
from django.db.models import Avg
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Event, Tag
from .permissions import IsOrganizerOrReadOnly
from .serializers import (
    ChangePasswordSerializer,
    MessageSerializer,
    PlatformSummarySerializer,
    CurrentUserSerializer,
    EventListSerializer,
    EventModelSerializer,
    UserRegistrationSerializer,
)


# --- PODEJŚCIE 1: Klasa bazowa APIView ---
class EventListAPIView(APIView):
    """Ręczna obsługa metod GET i POST wewnątrz klasy APIView."""

    def get(self, request):
        events = (
            Event.objects.filter(is_published=True)
            .select_related('category', 'organizer')
            .prefetch_related('tags')
        )
        serializer = EventListSerializer(events, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = EventModelSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(organizer=request.user)  # Lab 7: organizer z tokena
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# --- PODEJŚCIE 2: Widoki generyczne (generics.*) ---
class EventListCreateGenericView(generics.ListCreateAPIView):
    """GET (lista) + POST (tworzenie); lżejszy serializator dla GET."""
    queryset = Event.objects.select_related('category', 'organizer').prefetch_related('tags').all()

    def get_serializer_class(self):
        if self.request.method == 'GET':
            return EventListSerializer
        return EventModelSerializer

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)  # Lab 7: organizer z tokena


class EventRetrieveUpdateDestroyGenericView(generics.RetrieveUpdateDestroyAPIView):
    """GET (szczegóły), PUT, PATCH (edycja) oraz DELETE (usuwanie)."""
    queryset = Event.objects.select_related('category', 'organizer').prefetch_related('tags').all()
    serializer_class = EventModelSerializer
    # Lab 8: edytować i usuwać może tylko organizator (lub admin)
    permission_classes = [IsAuthenticatedOrReadOnly, IsOrganizerOrReadOnly]


# --- Lab 6, zadanie 4: statystyki platformy (APIView niezwiązany z jednym modelem) ---
class PlatformSummaryAPIView(APIView):
    """Zbiorcze statystyki platformy EventHub."""

    @extend_schema(summary="Statystyki platformy", responses={200: PlatformSummarySerializer})
    def get(self, request):
        published = Event.objects.filter(is_published=True)
        avg_price = published.aggregate(avg=Avg('price'))['avg'] or 0
        return Response({
            "total_published_events": published.count(),
            "upcoming_events_count": published.filter(date__gte=timezone.now()).count(),
            "free_events_count": published.filter(price=0).count(),
            "categories_count": Category.objects.count(),
            "tags_count": Tag.objects.count(),
            "average_ticket_price": f"{round(float(avg_price), 2):.2f}",
        }, status=status.HTTP_200_OK)


# --- Lab 7: rejestracja, profil bieżącego użytkownika i zmiana hasła ---

class UserRegisterView(generics.CreateAPIView):
    """Publiczny endpoint rejestracji nowych użytkowników."""
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]


class CurrentUserProfileView(generics.RetrieveUpdateAPIView):
    """Lab 7, zadanie 1: odczyt i edycja danych zalogowanego użytkownika (/events/api/me/)."""
    serializer_class = CurrentUserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    """Lab 7, zadanie 2: zmiana hasła zalogowanego użytkownika."""
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Zmiana hasła",
        request=ChangePasswordSerializer,
        responses={
            200: MessageSerializer,
            400: OpenApiResponse(description="Błędne dotychczasowe hasło lub zbyt słabe nowe hasło."),
            401: OpenApiResponse(description="Brak tokena JWT."),
        },
    )
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save()
        return Response({"message": "Hasło zostało pomyślnie zmienione."}, status=status.HTTP_200_OK)
