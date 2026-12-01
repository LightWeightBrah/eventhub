from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from .models import Category, Tag, Event, OrganizerProfile, Ticket, EventReview


# --- Lab 4: niskopoziomowy serializator (zostawiony dla serializer_shell_test) ---


class EventSerializer(serializers.Serializer):
    """
    Niskopoziomowy serializator modelu Event dziedziczący po serializers.Serializer.
    Wszystkie pola oraz operacje zapisu definiujemy jawnie.
    """
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(required=True, max_length=200)
    slug = serializers.SlugField(required=True, max_length=220)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source='category',
        write_only=False
    )
    organizer_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        source='organizer'
    )
    description = serializers.CharField(style={'base_template': 'textarea.html'})
    location = serializers.CharField(max_length=255)
    date = serializers.DateTimeField()
    capacity = serializers.IntegerField(min_value=1)
    price = serializers.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    is_published = serializers.BooleanField(default=True)
    created_at = serializers.DateTimeField(read_only=True)

    # Implementacja operacji utrwalania danych (saving instances):
    # Zob. https://www.django-rest-framework.org/api-guide/serializers/#saving-instances
    def create(self, validated_data):
        """
        Tworzy i zwraca nową instancję modelu Event na podstawie zwalidowanych danych.
        """
        return Event.objects.create(**validated_data)

    def update(self, instance, validated_data):
        """
        Aktualizuje istniejącą instancję modelu Event i zwraca ją.
        """
        instance.title = validated_data.get('title', instance.title)
        instance.slug = validated_data.get('slug', instance.slug)
        instance.category = validated_data.get('category', instance.category)
        instance.organizer = validated_data.get('organizer', instance.organizer)
        instance.description = validated_data.get('description', instance.description)
        instance.location = validated_data.get('location', instance.location)
        instance.date = validated_data.get('date', instance.date)
        instance.capacity = validated_data.get('capacity', instance.capacity)
        instance.price = validated_data.get('price', instance.price)
        instance.is_published = validated_data.get('is_published', instance.is_published)
        instance.save()
        return instance


# --- Lab 5: serializatory oparte na ModelSerializer ---

class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ['id', 'name', 'slug']
        read_only_fields = ['id']


class CategorySerializer(serializers.ModelSerializer):
    events_count = serializers.IntegerField(source='events.count', read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'events_count', 'created_at']
        read_only_fields = ['id', 'created_at', 'events_count']


def _is_online_url(location):
    return location.startswith(('http://', 'https://'))


class EventModelSerializer(serializers.ModelSerializer):
    # 1. Pola pomocnicze tylko do odczytu (zamiast samych kluczy obcych ID)
    category_name = serializers.ReadOnlyField(source='category.name')
    organizer_username = serializers.ReadOnlyField(source='organizer.username')

    # 2. Relacja ManyToMany (Tagi): pełne obiekty do odczytu, lista ID do zapisu
    tags_details = TagSerializer(source='tags', many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        source='tags',
        write_only=True,
        required=False
    )

    # 3. Pola dynamiczne wyliczane metodą (SerializerMethodField)
    is_free = serializers.SerializerMethodField()
    days_until_event = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'slug', 'category', 'category_name',
            'organizer', 'organizer_username', 'tags_details', 'tag_ids',
            'description', 'location', 'date', 'capacity', 'price',
            'is_free', 'days_until_event', 'is_published',
            'created_at', 'updated_at'
        ]
        # Lab 7: organizer ustawiany automatycznie z tokena JWT (perform_create)
        read_only_fields = ['id', 'organizer', 'created_at', 'updated_at']

    def get_is_free(self, obj) -> bool:
        """Zwraca True, jeśli wydarzenie jest bezpłatne."""
        return obj.price == 0

    def get_days_until_event(self, obj) -> int:
        """Liczba pełnych dni do rozpoczęcia wydarzenia (lub 0, jeśli już minęło)."""
        delta = obj.date - timezone.now()
        return max(0, delta.days)

    # Walidacja pojedynczego pola: data wydarzenia
    def validate_date(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Termin wydarzenia musi być datą w przyszłości!")
        return value

    # Walidacja pojedynczego pola: minimalna pojemność sali
    def validate_capacity(self, value):
        if value < 5:
            raise serializers.ValidationError("Minimalna liczba uczestników wydarzenia wynosi 5 osób.")
        return value

    # Walidacja krzyżowa całego obiektu (obsługuje też częściowy PATCH przez self.instance)
    def validate(self, attrs):
        title = attrs.get('title', getattr(self.instance, 'title', ''))
        price = attrs.get('price', getattr(self.instance, 'price', 0))
        is_published = attrs.get('is_published', getattr(self.instance, 'is_published', True))
        description = attrs.get('description', getattr(self.instance, 'description', ''))
        location = attrs.get('location', getattr(self.instance, 'location', ''))
        capacity = attrs.get('capacity', getattr(self.instance, 'capacity', 0))

        # Reguła 1: "darmowy"/"bezpłatny"/"free" w tytule wymusza cenę 0.00 PLN
        if any(word in title.lower() for word in ['darmow', 'bezpłatn', 'free']) and price > 0:
            raise serializers.ValidationError({
                "price": "Wydarzenie oznaczone w tytule jako bezpłatne nie może mieć ceny wyższej niż 0.00 PLN."
            })

        # Reguła 2: publikowane wydarzenie musi mieć opis min. 20 znaków
        if is_published and len(description.strip()) < 20:
            raise serializers.ValidationError({
                "description": "Opublikowane wydarzenie musi posiadać szczegółowy opis (minimum 20 znaków)."
            })

        # Zadanie 4a: wydarzenia online muszą mieć lokalizację w postaci URL
        text = f"{title} {description}".lower()
        if ('online' in text or 'webinar' in text) and not _is_online_url(location):
            raise serializers.ValidationError({
                "location": "Dla wydarzeń online pole lokalizacji musi zawierać poprawny adres URL (http:// lub https://)."
            })

        # Zadanie 4b: wydarzenia stacjonarne mają limit 1000 miejsc
        if not _is_online_url(location) and capacity > 1000:
            raise serializers.ValidationError({
                "capacity": "Wydarzenie stacjonarne nie może mieć więcej niż 1000 miejsc."
            })

        return attrs


# --- Lab 5, zadanie 3: lekki serializator listy wydarzeń ---

class EventListSerializer(serializers.ModelSerializer):
    category_name = serializers.ReadOnlyField(source='category.name')
    organizer_username = serializers.ReadOnlyField(source='organizer.username')
    is_free = serializers.SerializerMethodField()
    short_description = serializers.SerializerMethodField()
    tags_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'slug', 'category_name', 'organizer_username',
            'date', 'location', 'price', 'is_free', 'short_description', 'tags_count'
        ]

    def get_is_free(self, obj) -> bool:
        return obj.price == 0

    def get_short_description(self, obj) -> str:
        if len(obj.description) > 80:
            return obj.description[:80] + "..."
        return obj.description

    def get_tags_count(self, obj) -> int:
        # len() korzysta z prefetch_related('tags'), więc nie generuje dodatkowych zapytań
        return len(obj.tags.all())


# --- Lab 7: użytkownicy, profile, bilety i JWT ---

class OrganizerProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizerProfile
        fields = ['company_name', 'bio', 'website', 'is_verified']
        read_only_fields = ['is_verified']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
        style={'input_type': 'password'}
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'}
    )
    company_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'password', 'password_confirm', 'company_name'
        ]

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Użytkownik z tym adresem e-mail już istnieje.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Podane hasła nie są identyczne."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        company_name = validated_data.pop('company_name', '')

        # Tworzenie użytkownika z bezpiecznym haszowaniem hasła (PBKDF2)
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', '')
        )
        # Automatyczne utworzenie powiązanego profilu 1:1
        OrganizerProfile.objects.create(user=user, company_name=company_name)
        return user


class TicketSerializer(serializers.ModelSerializer):
    event_title = serializers.ReadOnlyField(source='event.title')
    event_date = serializers.ReadOnlyField(source='event.date')
    event_location = serializers.ReadOnlyField(source='event.location')
    user_username = serializers.ReadOnlyField(source='user.username')

    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_code', 'event', 'event_title',
            'event_date', 'event_location', 'user_username',
            'status', 'purchased_at'
        ]
        read_only_fields = ['id', 'ticket_code', 'status', 'purchased_at', 'user_username']

    def validate_event(self, event):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            existing = Ticket.objects.filter(event=event, user=request.user)
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError("Posiadasz już bilet na to wydarzenie.")
        if not event.is_published:
            raise serializers.ValidationError("Nie można kupić biletu na nieopublikowane wydarzenie.")
        return event


# Lab 7, zadanie 1: profil bieżącego użytkownika (/events/api/me/)
class CurrentUserSerializer(serializers.ModelSerializer):
    profile = OrganizerProfileSerializer(required=False)

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'date_joined', 'profile']
        read_only_fields = ['id', 'username', 'date_joined']

    def update(self, instance, validated_data):
        profile_data = validated_data.pop('profile', None)

        for attr in ('first_name', 'last_name', 'email'):
            if attr in validated_data:
                setattr(instance, attr, validated_data[attr])
        instance.save()

        if profile_data is not None:
            profile, _ = OrganizerProfile.objects.get_or_create(user=instance)
            for attr in ('company_name', 'bio', 'website'):
                if attr in profile_data:
                    setattr(profile, attr, profile_data[attr])
            profile.save()
        return instance


# Lab 7, zadanie 2: zmiana hasła
class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    new_password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password],
        style={'input_type': 'password'}
    )

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError("Dotychczasowe hasło jest nieprawidłowe.")
        return value

    def validate(self, attrs):
        if attrs['old_password'] == attrs['new_password']:
            raise serializers.ValidationError({"new_password": "Nowe hasło musi różnić się od dotychczasowego."})
        return attrs


# Lab 7, zadanie 4: własne pola w tokenie JWT i dane użytkownika w odpowiedzi /api/token/
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['email'] = user.email
        token['is_staff'] = user.is_staff
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = {
            'id': self.user.id,
            'username': self.user.username,
            'email': self.user.email,
        }
        return data


# --- Lab 8, zadanie 1 i 2: recenzje wydarzeń ---

class EventReviewSerializer(serializers.ModelSerializer):
    event_title = serializers.ReadOnlyField(source='event.title')
    user_username = serializers.ReadOnlyField(source='user.username')

    class Meta:
        model = EventReview
        fields = ['id', 'event', 'event_title', 'user_username', 'rating', 'comment', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate(self, attrs):
        request = self.context.get('request')
        event = attrs.get('event', getattr(self.instance, 'event', None))
        if request and request.user.is_authenticated and event is not None:
            existing = EventReview.objects.filter(event=event, user=request.user)
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                # Czytelny błąd 400 zamiast IntegrityError z bazy danych
                raise serializers.ValidationError({"event": "Wystawiłeś już recenzję temu wydarzeniu."})
        return attrs


# --- Lab 9: zmiana terminu i schematy odpowiedzi dla dokumentacji OpenAPI ---

class RescheduleEventSerializer(serializers.Serializer):
    """Walidacja nowego terminu wydarzenia (akcja /reschedule/)."""
    new_date = serializers.DateTimeField()

    def validate_new_date(self, value):
        if value <= timezone.now():
            raise serializers.ValidationError("Nowy termin wydarzenia musi być datą w przyszłości.")
        return value


class ErrorSerializer(serializers.Serializer):
    error = serializers.CharField()


class BookingResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    ticket = TicketSerializer()


class RescheduleResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    old_date = serializers.DateTimeField()
    new_date = serializers.DateTimeField()
    affected_participants_count = serializers.IntegerField()


class EventStatsSerializer(serializers.Serializer):
    event_id = serializers.IntegerField()
    title = serializers.CharField()
    capacity = serializers.IntegerField()
    tickets_sold = serializers.IntegerField()
    checked_in_attendees = serializers.IntegerField()
    cancelled_tickets = serializers.IntegerField()
    available_seats = serializers.IntegerField()
    occupancy_rate_percent = serializers.FloatField()
    total_revenue_pln = serializers.FloatField()
    reviews_count = serializers.IntegerField()
    average_rating = serializers.FloatField(allow_null=True)


class MessageSerializer(serializers.Serializer):
    message = serializers.CharField()


class PlatformSummarySerializer(serializers.Serializer):
    total_published_events = serializers.IntegerField()
    upcoming_events_count = serializers.IntegerField()
    free_events_count = serializers.IntegerField()
    categories_count = serializers.IntegerField()
    tags_count = serializers.IntegerField()
    average_ticket_price = serializers.CharField()
