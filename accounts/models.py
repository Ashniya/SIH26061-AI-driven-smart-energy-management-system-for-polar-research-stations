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

    # Station assignment: primary station (for operators, only this station is accessible)
    # Uses station CODE strings (e.g. 'MAIT', 'BHAR', 'HIMA') stored directly.
    # Kept as CharField (not FK) to avoid circular imports with stations app.
    station_affiliation = models.CharField(
        max_length=100, blank=True,
        help_text='Primary station code(s), comma-separated. e.g. MAIT or MAIT,BHAR'
    )

    # Whether account is active/approved by admin
    is_active_account = models.BooleanField(
        default=True,
        help_text='Admin can deactivate an operator without deleting the account.'
    )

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

    def get_allowed_station_codes(self):
        """Return list of station codes this user can access."""
        if self.is_administrator():
            # Admins can access all stations
            return None  # None means unrestricted
        if not self.station_affiliation.strip():
            return []
        return [c.strip().upper() for c in self.station_affiliation.split(',') if c.strip()]

    def can_access_station(self, station_code):
        """Check whether this user can access a given station code."""
        if self.is_administrator():
            return True
        allowed = self.get_allowed_station_codes()
        if allowed is None:
            return True
        return station_code.upper() in allowed

    @property
    def primary_station_code(self):
        """Return the first (primary) assigned station code."""
        codes = self.get_allowed_station_codes()
        if codes:
            return codes[0]
        return None
