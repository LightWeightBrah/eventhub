"""Lab 6: widoki klasowe DRF – APIView oraz widoki generyczne (generics.*)."""
from django.db.models import Avg
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Category, Event, Tag
from .serializers import EventListSerializer, EventModelSerializer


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
            serializer.save()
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


class EventRetrieveUpdateDestroyGenericView(generics.RetrieveUpdateDestroyAPIView):
    """GET (szczegóły), PUT, PATCH (edycja) oraz DELETE (usuwanie)."""
    queryset = Event.objects.select_related('category', 'organizer').prefetch_related('tags').all()
    serializer_class = EventModelSerializer


# --- Lab 6, zadanie 4: statystyki platformy (APIView niezwiązany z jednym modelem) ---
class PlatformSummaryAPIView(APIView):
    """Zbiorcze statystyki platformy EventHub."""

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
