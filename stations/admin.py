"""stations/admin.py"""
from django.contrib import admin
from .models import Station, EnergyReading


@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'region', 'status', 'personnel_count', 'total_installed_capacity_kw')
    list_filter = ('region', 'status')
    search_fields = ('name', 'code')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(EnergyReading)
class EnergyReadingAdmin(admin.ModelAdmin):
    list_display = ('station', 'timestamp', 'total_generation_kw', 'total_load_kw', 'battery_soc_pct')
    list_filter = ('station',)
    date_hierarchy = 'timestamp'
    ordering = ('-timestamp',)
