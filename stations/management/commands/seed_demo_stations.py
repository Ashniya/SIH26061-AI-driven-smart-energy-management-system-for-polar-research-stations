"""stations/management/commands/seed_demo_stations.py
Run with: python manage.py seed_demo_stations
"""
from django.core.management.base import BaseCommand
from stations.models import Station


DEMO_STATIONS = [
    {
        'name': 'Maitri Research Station',
        'code': 'MAIT',
        'region': 'antarctic',
        'latitude': -70.7669,
        'longitude': 11.7253,
        'altitude_m': 130,
        'personnel_count': 25,
        'total_installed_capacity_kw': 250.0,
        'battery_capacity_kwh': 500.0,
        'solar_capacity_kw': 50.0,
        'wind_capacity_kw': 80.0,
        'diesel_capacity_kw': 120.0,
        'description': 'India\'s permanent Antarctic research station, established 1989.',
        'status': 'operational',
    },
    {
        'name': 'Bharati Research Station',
        'code': 'BHAR',
        'region': 'antarctic',
        'latitude': -69.4065,
        'longitude': 76.1924,
        'altitude_m': 35,
        'personnel_count': 23,
        'total_installed_capacity_kw': 200.0,
        'battery_capacity_kwh': 400.0,
        'solar_capacity_kw': 40.0,
        'wind_capacity_kw': 100.0,
        'diesel_capacity_kw': 60.0,
        'description': 'India\'s second permanent Antarctic station, established 2012.',
        'status': 'operational',
    },
    {
        'name': 'Himadri Arctic Station',
        'code': 'HIMA',
        'region': 'arctic',
        'latitude': 78.9256,
        'longitude': 11.9235,
        'altitude_m': 10,
        'personnel_count': 6,
        'total_installed_capacity_kw': 80.0,
        'battery_capacity_kwh': 200.0,
        'solar_capacity_kw': 30.0,
        'wind_capacity_kw': 30.0,
        'diesel_capacity_kw': 20.0,
        'description': 'India\'s Arctic research station at Ny-Ålesund, Svalbard.',
        'status': 'operational',
    },
]


class Command(BaseCommand):
    help = 'Seed the database with demo polar research stations'

    def handle(self, *args, **options):
        created = 0
        for data in DEMO_STATIONS:
            _, is_new = Station.objects.update_or_create(code=data['code'], defaults=data)
            if is_new:
                created += 1
                self.stdout.write(self.style.SUCCESS(f"  Created station: {data['code']}"))
            else:
                self.stdout.write(f"  Updated station: {data['code']}")
        self.stdout.write(self.style.SUCCESS(f'Done. {created} new stations created.'))
