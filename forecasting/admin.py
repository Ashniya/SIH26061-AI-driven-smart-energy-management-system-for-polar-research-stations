"""forecasting/admin.py"""
from django.contrib import admin
from .models import ForecastRun


@admin.register(ForecastRun)
class ForecastRunAdmin(admin.ModelAdmin):
    list_display = ('pk', 'station', 'forecast_type', 'horizon_hours', 'mae', 'rmse', 'created_at')
    list_filter = ('forecast_type', 'station')
    readonly_fields = ('created_at', 'predictions_json')
