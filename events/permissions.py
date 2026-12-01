"""Lab 8: własne klasy uprawnień (autoryzacja obiektowa i RBAC)."""
from rest_framework import permissions

from .models import Ticket


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    Odczyt (GET, HEAD, OPTIONS) dostępny dla każdego.
    Modyfikacja (POST, PUT, PATCH, DELETE) wyłącznie dla administratorów (is_staff).
    """
    message = "Tylko administratorzy mogą modyfikować słowniki kategorii i tagów."

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)


class IsOrganizerOrReadOnly(permissions.BasePermission):
    """
    Uprawnienie obiektowe dla modelu Event:
    - odczyt dozwolony dla każdego,
    - edycja, usunięcie i akcje zarządcze tylko dla organizatora wydarzenia lub administratora.
    """
    message = "Nie jesteś organizatorem tego wydarzenia. Brak uprawnień do modyfikacji."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.organizer == request.user or request.user.is_staff


class IsTicketOwnerOrEventOrganizer(permissions.BasePermission):
    """
    Uprawnienie obiektowe dla modelu Ticket: dostęp ma właściciel biletu,
    organizator wydarzenia, na które wystawiono bilet, oraz administrator.
    """
    message = "Dostęp do biletu posiada wyłącznie jego właściciel lub organizator wydarzenia."

    def has_object_permission(self, request, view, obj):
        if request.user.is_staff:
            return True
        return obj.user == request.user or obj.event.organizer == request.user


class IsEventOrganizer(permissions.BasePermission):
    """
    Lab 9: dostęp tylko dla organizatora wydarzenia lub administratora - także dla GET.
    Używane przy raporcie /stats/, którego nie powinien czytać nikt poza organizatorem.
    """
    message = "Raport wydarzenia jest dostępny wyłącznie dla jego organizatora."

    def has_object_permission(self, request, view, obj):
        return obj.organizer == request.user or request.user.is_staff


# --- Lab 8, zadanie 1 ---
class IsReviewAuthorOrReadOnly(permissions.BasePermission):
    """Recenzje może czytać każdy; edytować i usuwać tylko autor lub administrator."""
    message = "Możesz edytować lub usuwać wyłącznie własne recenzje."

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.user == request.user or request.user.is_staff


# --- Lab 8, zadanie 2 ---
class HasConfirmedTicketForEvent(permissions.BasePermission):
    """Recenzję (POST) może dodać tylko uczestnik z potwierdzonym lub wykorzystanym biletem."""
    message = "Możesz ocenić tylko to wydarzenie, na które posiadasz potwierdzony lub wykorzystany bilet."

    def has_permission(self, request, view):
        if request.method != 'POST':
            return True
        event_id = request.data.get('event')
        if not event_id:
            # Brak pola 'event' - niech serializator zwróci czytelny błąd 400
            return True
        return Ticket.objects.filter(
            event_id=event_id,
            user=request.user,
            status__in=['confirmed', 'used'],
        ).exists()
