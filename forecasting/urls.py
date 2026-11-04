"""forecasting/urls.py"""
from django.urls import path
from . import views

app_name = 'forecasting'

urlpatterns = [
    path('<str:station_code>/', views.forecast_list, name='list'),
    path('detail/<int:pk>/', views.forecast_detail, name='detail'),
]
