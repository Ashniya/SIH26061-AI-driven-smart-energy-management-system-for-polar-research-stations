"""energy/urls.py"""
from django.urls import path
from . import views

app_name = 'energy'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('devops/', views.devops_infrastructure, name='devops_infrastructure'),
    path('optimizations/', views.optimization_list, name='optimization_list'),
    path('optimizations/<int:run_id>/review/', views.review_optimization, name='review_optimization'),
    path('optimize/<str:station_code>/', views.trigger_optimization, name='trigger_optimization'),
    path('sync-weather/', views.sync_live_weather_view, name='sync_weather'),
    path('operator/', views.operator_dashboard, name='operator_dashboard'),
    path('researcher/', views.researcher_dashboard, name='researcher_dashboard'),
]
