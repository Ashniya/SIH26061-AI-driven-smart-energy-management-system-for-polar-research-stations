"""Management command to sync live Open-Meteo weather telemetry for polar stations."""
from django.core.management.base import BaseCommand

from stations.models import Station
from stations.weather import WeatherAPIError, sync_station_live_reading


class Command(BaseCommand):
    help = 'Fetch live Open-Meteo weather data and record current EnergyReading snapshots.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--station',
            type=str,
            help='Optional station code (e.g., BHAR, MAIT, HIMA). Syncs all stations if omitted.',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Bypass the 15-minute weather cache and fetch fresh data from Open-Meteo.',
        )

    def handle(self, *args, **options):
        code = options.get('station')
        force = bool(options.get('force'))
        stations = Station.objects.filter(code=code.upper()) if code else Station.objects.all()

        if not stations.exists():
            self.stderr.write(self.style.WARNING('No matching stations found.'))
            return

        for station in stations:
            try:
                reading = sync_station_live_reading(station, force_refresh=force)
                self.stdout.write(
                    self.style.SUCCESS(
                        f'{station.code}: synced temp={reading.ambient_temp_c}C, '
                        f'wind={reading.wind_output_kw}kW ({reading.wind_speed_ms}m/s), '
                        f'solar={reading.solar_output_kw}kW, load={reading.total_load_kw}kW'
                    )
                )
            except WeatherAPIError as exc:
                self.stderr.write(self.style.ERROR(f'{station.code}: {exc}'))
