"""stations/models.py — Polar Research Station data models."""
from django.db import models
from django.utils import timezone


class Station(models.Model):
    """A polar research station with energy infrastructure metadata."""

    REGION_CHOICES = [
        ('arctic', 'Arctic'),
        ('antarctic', 'Antarctic'),
        ('sub_arctic', 'Sub-Arctic'),
        ('sub_antarctic', 'Sub-Antarctic'),
    ]

    STATUS_CHOICES = [
        ('operational', 'Operational'),
        ('standby', 'Standby'),
        ('maintenance', 'Maintenance'),
        ('offline', 'Offline'),
    ]

    name = models.CharField(max_length=200, unique=True)
    code = models.CharField(max_length=10, unique=True, help_text='Short station identifier, e.g. MAIT')
    region = models.CharField(max_length=20, choices=REGION_CHOICES, default='antarctic')
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    altitude_m = models.FloatField(default=0.0, help_text='Altitude in metres')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='operational')
    personnel_count = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    established_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Energy infrastructure
    total_installed_capacity_kw = models.FloatField(default=0.0, help_text='Total generator capacity kW')
    battery_capacity_kwh = models.FloatField(default=0.0, help_text='Total battery storage kWh')
    solar_capacity_kw = models.FloatField(default=0.0)
    wind_capacity_kw = models.FloatField(default=0.0)
    diesel_capacity_kw = models.FloatField(default=0.0)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.code} — {self.name}"

    @property
    def renewable_fraction(self):
        total = self.solar_capacity_kw + self.wind_capacity_kw + self.diesel_capacity_kw
        if total == 0:
            return 0.0
        return (self.solar_capacity_kw + self.wind_capacity_kw) / total


class EnergyReading(models.Model):
    """Real-time/historic energy reading snapshot for a station."""

    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name='readings')
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)

    # Generation (kW)
    solar_output_kw = models.FloatField(default=0.0)
    wind_output_kw = models.FloatField(default=0.0)
    diesel_output_kw = models.FloatField(default=0.0)
    total_generation_kw = models.FloatField(default=0.0)

    # Load (kW)
    total_load_kw = models.FloatField(default=0.0)
    critical_load_kw = models.FloatField(default=0.0)

    # Storage
    battery_soc_pct = models.FloatField(default=0.0, help_text='State of charge 0-100')
    battery_power_kw = models.FloatField(default=0.0, help_text='Positive=charging, negative=discharging')

    # Environment
    ambient_temp_c = models.FloatField(null=True, blank=True)
    wind_speed_ms = models.FloatField(null=True, blank=True)
    solar_irradiance_wm2 = models.FloatField(null=True, blank=True)

    # Optimizer output
    optimizer_mode = models.CharField(max_length=50, blank=True, default='')
    cost_usd_hr = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [models.Index(fields=['station', 'timestamp'])]

    def __str__(self):
        return f"{self.station.code} @ {self.timestamp:%Y-%m-%d %H:%M}"
