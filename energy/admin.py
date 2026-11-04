"""energy/admin.py"""
from django.contrib import admin
from .models import OptimizationRun


@admin.register(OptimizationRun)
class OptimizationRunAdmin(admin.ModelAdmin):
    list_display = ('pk', 'station', 'status', 'objective_value', 'solve_time_s', 'started_at', 'triggered_by')
    list_filter = ('status', 'station')
    readonly_fields = ('started_at', 'finished_at', 'result_json')
    search_fields = ('station__code', 'triggered_by')
