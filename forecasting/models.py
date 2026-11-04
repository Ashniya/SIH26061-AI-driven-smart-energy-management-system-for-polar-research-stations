"""forecasting/models.py — Stored forecast records."""
from django.db import models
from stations.models import Station


class ForecastRun(models.Model):
    """A forecasting run (solar / wind / load) for a station."""

    FORECAST_TYPES = [
        ('solar', 'Solar Irradiance'),
        ('wind', 'Wind Speed'),
        ('load', 'Electrical Load'),
        ('combined', 'Combined'),
    ]

    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='forecasts')
    forecast_type = models.CharField(max_length=20, choices=FORECAST_TYPES, default='combined')
    created_at = models.DateTimeField(auto_now_add=True)
    horizon_hours = models.PositiveIntegerField(default=24)

    # JSON array of hourly predictions
    predictions_json = models.JSONField(default=list)
    mae = models.FloatField(null=True, blank=True, help_text='Mean Absolute Error')
    rmse = models.FloatField(null=True, blank=True, help_text='Root Mean Squared Error')
    model_name = models.CharField(max_length=100, blank=True, default='hybrid_ensemble')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Forecast [{self.forecast_type}] {self.station.code} @ {self.created_at:%Y-%m-%d %H:%M}"
