from django.urls import path
from . import views, api_views

app_name = 'events'

urlpatterns = [
    path('', views.event_list, name='event-list'),
    path('welcome/', views.welcome_view, name='events-welcome'),
    path('about/', views.about_view, name='events-about'),
    path('event/<slug:slug>/', views.event_detail, name='event-detail'),
    path('category/<slug:category_slug>/', views.events_by_category, name='events-by-category'),

    # Endpointy REST API (DRF - widoki funkcyjne, Lab 5)
    path('api/events/', api_views.event_list_create_api, name='api-event-list-create'),
    path('api/events/<int:pk>/', api_views.event_detail_api, name='api-event-detail'),
    path('api/categories/', api_views.category_list_api, name='api-category-list'),
    path('api/categories/<int:pk>/', api_views.category_detail_api, name='api-category-detail'),
    path('api/tags/', api_views.tag_list_create_api, name='api-tag-list-create'),
]
