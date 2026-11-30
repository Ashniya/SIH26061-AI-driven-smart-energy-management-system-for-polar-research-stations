"""Accounts URL configuration."""
from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('google/', views.google_login, name='google_login'),
    path('google/oauth/', views.google_oauth_redirect, name='google_oauth_redirect'),
    path('google/callback/', views.google_login, name='google_callback'),
    path('profile/', views.profile_view, name='profile'),
    # User management (admin only)
    path('users/', views.user_management, name='user_management'),
    path('users/create/', views.create_user, name='create_user'),
    path('users/<int:user_id>/edit/', views.edit_user, name='edit_user'),
    path('users/<int:user_id>/toggle/', views.toggle_user_active, name='toggle_user_active'),
]
