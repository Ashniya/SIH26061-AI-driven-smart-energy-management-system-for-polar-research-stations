"""energy/urls.py"""
from django.urls import path
from . import views

app_name = 'energy'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('optimizations/', views.optimization_list, name='optimization_list'),
    path('optimize/<str:station_code>/', views.trigger_optimization, name='trigger_optimization'),
]
