from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views, cbv_views
from .viewsets import CategoryViewSet, EventReviewViewSet, EventViewSet, TagViewSet, TicketViewSet

app_name = 'events'

# Router generuje trasy względne (categories/, events/, tags/ ...) wraz z akcjami @action
router = DefaultRouter()
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'events', EventViewSet, basename='event')
router.register(r'tags', TagViewSet, basename='tag')
router.register(r'tickets', TicketViewSet, basename='ticket')
router.register(r'reviews', EventReviewViewSet, basename='review')

urlpatterns = [
    # 1. Widoki HTML (Lab 1 i Lab 3)
    path('', views.event_list, name='event-list'),
    path('welcome/', views.welcome_view, name='events-welcome'),
    path('about/', views.about_view, name='events-about'),
    path('event/<slug:slug>/', views.event_detail, name='event-detail'),
    path('category/<slug:category_slug>/', views.events_by_category, name='events-by-category'),

    # 2. Widoki generyczne CBV (porównawczo, Lab 6)
    path('api/cbv/events/', cbv_views.EventListCreateGenericView.as_view(), name='generic-event-list'),
    path('api/cbv/events/<int:pk>/', cbv_views.EventRetrieveUpdateDestroyGenericView.as_view(), name='generic-event-detail'),

    # 3. Konta użytkowników (Lab 7)
    path('api/register/', cbv_views.UserRegisterView.as_view(), name='api-register'),
    path('api/me/', cbv_views.CurrentUserProfileView.as_view(), name='api-me'),
    path('api/change-password/', cbv_views.ChangePasswordView.as_view(), name='api-change-password'),

    # 4. Statystyki platformy (APIView) - przed routerem, żeby 'summary/' nie trafiło do routera
    path('api/v1/summary/', cbv_views.PlatformSummaryAPIView.as_view(), name='api-summary'),

    # 5. Docelowe REST API (ViewSety + DefaultRouter) pod prefiksem wersji v1
    path('api/v1/', include(router.urls)),
]
