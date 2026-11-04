"""energy/models.py — Optimisation run records."""
from django.db import models
from stations.models import Station


class OptimizationRun(models.Model):
    """Records a completed MILP optimisation run for a station."""

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    ]

    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='optimization_runs')
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    # Configuration snapshot (JSON)
    config_json = models.JSONField(default=dict, blank=True)

    # Results
    objective_value = models.FloatField(null=True, blank=True, help_text='Total cost (USD)')
    solve_time_s = models.FloatField(null=True, blank=True)
    renewable_fraction = models.FloatField(null=True, blank=True)
    result_json = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)

    triggered_by = models.CharField(max_length=100, blank=True, default='manual')

    class Meta:
        ordering = ['-started_at']

    def __str__(self):
        return f"Run #{self.pk} [{self.station.code}] {self.status}"
