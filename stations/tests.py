"""Unit tests for stations app."""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from stations.models import Station, EnergyReading


class StationModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testop', password='Password123!')
        self.station = Station.objects.create(
            name='Bharati Test Station',
            code='BHAR',
            region='antarctic',
            latitude=-69.4,
            longitude=76.1,
            solar_capacity_kw=40.0,
            wind_capacity_kw=60.0,
            diesel_capacity_kw=100.0,
            battery_capacity_kwh=300.0,
        )

    def test_station_creation_and_properties(self):
        self.assertEqual(str(self.station), 'BHAR — Bharati Test Station')
        self.assertAlmostEqual(self.station.renewable_fraction, 0.5)

    def test_energy_reading_creation(self):
        reading = EnergyReading.objects.create(
            station=self.station,
            solar_output_kw=25.0,
            wind_output_kw=35.0,
            diesel_output_kw=10.0,
            total_generation_kw=70.0,
            total_load_kw=65.0,
            battery_soc_pct=85.0
        )
        self.assertEqual(reading.station, self.station)
        self.assertEqual(reading.battery_soc_pct, 85.0)

    def test_station_views_require_login(self):
        resp = self.client.get(reverse('stations:list'))
        self.assertEqual(resp.status_code, 302)

    def test_station_list_and_detail_authenticated(self):
        self.client.login(username='testop', password='Password123!')
        resp = self.client.get(reverse('stations:list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Bharati Test Station')

        resp_detail = self.client.get(reverse('stations:detail', kwargs={'code': 'BHAR'}))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'BHAR')

    def test_station_readings_api(self):
        self.client.login(username='testop', password='Password123!')
        resp = self.client.get(reverse('stations:readings_api', kwargs={'code': 'BHAR'}))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['station'], 'BHAR')
