"""alerts/models.py — Safety and energy alert records."""
from django.db import models
from django.utils import timezone
from stations.models import Station


class Alert(models.Model):
    """Safety or energy alert raised for a station."""

    SEVERITY_CHOICES = [
        ('info', 'Info'),
        ('warning', 'Warning'),
        ('critical', 'Critical'),
        ('emergency', 'Emergency'),
    ]

    CATEGORY_CHOICES = [
        ('battery_low', 'Battery Low'),
        ('overload', 'System Overload'),
        ('sensor_fault', 'Sensor Fault'),
        ('optimizer_fail', 'Optimizer Failure'),
        ('fuel_low', 'Fuel Level Low'),
        ('temp_extreme', 'Extreme Temperature'),
        ('renewable_loss', 'Renewable Source Loss'),
        ('general', 'General'),
    ]

    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='alerts')
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='info')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='general')
    title = models.CharField(max_length=200)
    message = models.TextField()
    is_active = models.BooleanField(default=True, db_index=True)
    raised_at = models.DateTimeField(default=timezone.now, db_index=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        'auth.User', null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_alerts'
    )

    class Meta:
        ordering = ['-raised_at']

    def __str__(self):
        return f"[{self.severity.upper()}] {self.station.code}: {self.title}"

    def resolve(self, user=None):
        self.is_active = False
        self.resolved_at = timezone.now()
        self.resolved_by = user
        self.save()
