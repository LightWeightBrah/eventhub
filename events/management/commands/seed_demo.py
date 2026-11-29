"""
Wypełnia bazę przykładowymi danymi do prezentacji (Lab 2, 5, 7, 8):
3 kategorie, 6 tagów, 6 wydarzeń (w tym 1 szkic), konta demo, bilety i recenzję.

Użycie:
    python manage.py seed_demo

Komendę można uruchamiać wielokrotnie - przy każdym uruchomieniu daty wydarzeń
są przesuwane w przyszłość względem dzisiejszego dnia.

Konta demo (tylko lokalny development!):
    adam_organizator / EventHub-Demo-2026  - organizator 2 wydarzeń i szkicu
    ewa_uczestnik    / EventHub-Demo-2026  - uczestniczka z biletami i recenzją
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from events.models import Category, Event, EventReview, OrganizerProfile, Tag, Ticket

DEMO_PASSWORD = 'EventHub-Demo-2026'


class Command(BaseCommand):
    help = "Tworzy przykładowe dane demo (można uruchamiać wielokrotnie)."

    def _demo_user(self, username, email, company_name='', verified=False):
        user, created = User.objects.get_or_create(username=username, defaults={'email': email})
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        OrganizerProfile.objects.get_or_create(
            user=user, defaults={'company_name': company_name, 'is_verified': verified}
        )
        return user

    def handle(self, *args, **options):
        admin = User.objects.filter(is_superuser=True).first()
        if admin is None:
            admin, _ = User.objects.get_or_create(username='organizator')
            admin.set_unusable_password()
            admin.save()

        adam = self._demo_user('adam_organizator', 'adam@eventhub.test', 'Adam Events', verified=True)
        ewa = self._demo_user('ewa_uczestnik', 'ewa@eventhub.test')
        organizers = {'admin': admin, 'adam': adam}

        categories = {}
        for name, slug, desc in [
            ('Technologia', 'technologia', 'Konferencje i meetupy IT.'),
            ('Biznes', 'biznes', 'Wydarzenia branżowe i networkingowe.'),
            ('Warsztaty', 'warsztaty', 'Praktyczne warsztaty projektowe.'),
        ]:
            categories[slug], _ = Category.objects.get_or_create(
                slug=slug, defaults={'name': name, 'description': desc}
            )

        tags = {}
        for name in ['python', 'django', 'ai', 'backend', 'networking', 'design']:
            tags[name], _ = Tag.objects.get_or_create(slug=name, defaults={'name': name})

        # Wydarzenia zawsze o 18:00 czasu lokalnego
        now = timezone.localtime().replace(hour=18, minute=0, second=0, microsecond=0)
        # (tytuł, slug, kategoria, organizator, opis, miejsce, za ile dni, miejsca, cena, opublikowane, tagi)
        events = [
            ('Django Conference 2026', 'django-conference-2026', 'technologia', 'admin',
             'Dwudniowa konferencja o Django, DRF i nowoczesnym backendzie w Pythonie.',
             'Olsztyn, Centrum Konferencyjne UWM', 20, 300, '149.00', True, ['python', 'django', 'backend']),
            ('Meetup Python Olsztyn', 'meetup-python-olsztyn', 'technologia', 'admin',
             'Otwarte spotkanie społeczności Pythona. Lightning talki i networking.',
             'Olsztyn, Browar Dziki', 7, 60, '0.00', True, ['python', 'networking']),
            ('Forum Przedsiębiorców Warmii i Mazur', 'forum-przedsiebiorcow', 'biznes', 'admin',
             'Spotkanie lokalnych firm, panele dyskusyjne i wymiana kontaktów.',
             'Olsztyn, Hotel Warmiński', 35, 120, '89.00', True, ['networking']),
            ('Warsztaty Design i UX', 'warsztaty-design-ux', 'warsztaty', 'adam',
             'Praktyczne warsztaty projektowania interfejsów, prototypy w Figmie.',
             'https://meet.eventhub.test/design-ux', 14, 25, '59.00', True, ['design']),
            ('Warsztaty Git dla początkujących', 'warsztaty-git', 'warsztaty', 'adam',
             'Bezpłatne warsztaty: commity, gałęzie, GitHub i praca w zespole.',
             'Olsztyn, WMiI UWM, sala 101', 10, 30, '0.00', True, ['backend']),
            ('Hackathon AI (szkic)', 'hackathon-ai-szkic', 'technologia', 'adam',
             'Weekendowy hackathon z modelami AI - szkic, jeszcze nieopublikowany.',
             'Olsztyn, WMiI UWM, aula', 28, 80, '0.00', False, ['ai', 'python']),
        ]
        created = 0
        for (title, slug, cat_slug, org, desc, location, days, capacity,
             price, published, event_tags) in events:
            event, was_created = Event.objects.get_or_create(
                slug=slug,
                defaults={
                    'title': title,
                    'category': categories[cat_slug],
                    'organizer': organizers[org],
                    'description': desc,
                    'location': location,
                    'date': now + timedelta(days=days),
                    'capacity': capacity,
                    'price': Decimal(price),
                    'is_published': published,
                },
            )
            created += int(was_created)
            # Daty zawsze w przyszłości, organizatorzy zgodni z danymi demo
            event.date = now + timedelta(days=days)
            event.organizer = organizers[org]
            event.location = location
            event.save(update_fields=['date', 'organizer', 'location', 'updated_at'])
            event.tags.add(*[tags[t] for t in event_tags])

        git = Event.objects.get(slug='warsztaty-git')
        conference = Event.objects.get(slug='django-conference-2026')
        Ticket.objects.get_or_create(event=git, user=ewa, defaults={'status': 'confirmed'})
        Ticket.objects.get_or_create(event=conference, user=ewa, defaults={'status': 'confirmed'})
        EventReview.objects.get_or_create(
            event=git, user=ewa,
            defaults={'rating': 5, 'comment': 'Świetne warsztaty, wszystko jasno wytłumaczone!'}
        )

        self.stdout.write(self.style.SUCCESS(
            f"Gotowe: {Category.objects.count()} kategorii, "
            f"{Event.objects.count()} wydarzeń (nowych: {created}), {Tag.objects.count()} tagów, "
            f"{Ticket.objects.count()} biletów, {EventReview.objects.count()} recenzji. "
            f"Konta demo: adam_organizator, ewa_uczestnik (hasło: {DEMO_PASSWORD})."
        ))
