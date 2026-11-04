"""Accounts models — UserProfile extending Django's built-in User."""
from django.db import models
from django.contrib.auth.models import User


ROLE_CHOICES = [
    ('administrator', 'Administrator'),
    ('station_operator', 'Station Operator'),
    ('viewer', 'Read-only Viewer'),
]


class UserProfile(models.Model):
    """Extended profile for POLARGRID users."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='viewer')
    station_affiliation = models.CharField(max_length=100, blank=True)
    receive_alert_emails = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

    def is_administrator(self):
        return self.role == 'administrator' or self.user.is_superuser

    def is_operator(self):
        return self.role in ('administrator', 'station_operator') or self.user.is_superuser
