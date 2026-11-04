"""stations/urls.py"""
from django.urls import path
from . import views

app_name = 'stations'

urlpatterns = [
    path('', views.station_list, name='list'),
    path('<str:code>/', views.station_detail, name='detail'),
    path('<str:code>/readings.json', views.station_readings_api, name='readings_api'),
]
