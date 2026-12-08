"""Unit tests for stations app."""
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone
from accounts.models import UserProfile
from stations.models import Station, EnergyReading
from stations.weather import WeatherAPIError, get_estimated_readings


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
        self.assertContains(resp, 'href="/energy/dashboard/"')

        resp_detail = self.client.get(reverse('stations:detail', kwargs={'code': 'BHAR'}))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'BHAR')

    def test_admin_brand_link_returns_to_global_fleet_dashboard(self):
        UserProfile.objects.create(user=self.user, role='administrator')
        self.client.login(username='testop', password='Password123!')

        response = self.client.get(reverse('stations:list'))

        self.assertContains(response, 'href="/energy/admin-dashboard/"')
        self.assertContains(response, 'aria-label="POLARGRID dashboard"')

    def test_operator_station_list_only_shows_assigned_station(self):
        Station.objects.create(
            name='Maitri Test Station',
            code='MAIT',
            region='antarctic',
            latitude=-70.7,
            longitude=11.7,
        )
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='MAIT',
        )
        self.client.login(username='testop', password='Password123!')

        response = self.client.get(reverse('stations:list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Maitri Test Station')
        self.assertNotContains(response, 'Bharati Test Station')

    def test_operator_redirected_from_unassigned_station(self):
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='MAIT',
        )
        self.client.login(username='testop', password='Password123!')

        response = self.client.get(
            reverse('stations:detail', kwargs={'code': 'BHAR'})
        )

        self.assertRedirects(
            response,
            reverse('stations:detail', kwargs={'code': 'MAIT'}),
            fetch_redirect_response=False,
        )

    def test_operator_cannot_read_unassigned_station_telemetry(self):
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='MAIT',
        )
        self.client.login(username='testop', password='Password123!')

        response = self.client.get(
            reverse('stations:readings_api', kwargs={'code': 'BHAR'})
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {'error': 'Access denied for this station.'})

    def test_station_readings_api(self):
        self.client.login(username='testop', password='Password123!')
        with patch(
            'stations.views.get_estimated_readings',
            return_value=[{
                'ts': '2026-12-01T00:00:00+00:00',
                'solar': 2,
                'wind': 3,
                'load': 45,
                'temp': -10,
                'wind_speed_ms': 8.5,
                'irradiance_wm2': 125.0,
                'precipitation_probability_pct': 20,
                'cloud_cover_pct': 50,
                'weather_code': 3,
            }],
        ):
            resp = self.client.get(reverse('stations:readings_api', kwargs={'code': 'BHAR'}))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['station'], 'BHAR')
        self.assertEqual(resp.json()['source'], 'weather_estimate')
        self.assertEqual(resp.json()['readings'][0]['wind_speed_ms'], 8.5)

    def test_forecast_api_can_force_a_fresh_weather_request(self):
        self.client.login(username='testop', password='Password123!')
        with patch('stations.views.get_estimated_readings', return_value=[]) as get_weather:
            response = self.client.get(
                reverse('stations:readings_api', kwargs={'code': 'BHAR'}),
                {'mode': 'forecast', 'refresh': '1'},
            )

        self.assertEqual(response.status_code, 200)
        get_weather.assert_called_once_with(self.station, force_refresh=True)

    def test_station_readings_api_reports_weather_service_failure(self):
        self.client.login(username='testop', password='Password123!')
        with patch(
            'stations.views.get_estimated_readings',
            side_effect=WeatherAPIError('Weather service unavailable'),
        ):
            response = self.client.get(
                reverse('stations:readings_api', kwargs={'code': 'BHAR'})
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['source'], 'unavailable')

    def test_station_readings_api_prefers_real_telemetry(self):
        self.client.login(username='testop', password='Password123!')
        EnergyReading.objects.create(
            station=self.station,
            timestamp=timezone.now(),
            solar_output_kw=12,
            wind_output_kw=8,
            total_load_kw=40,
        )
        with patch('stations.views.get_estimated_readings') as get_estimates:
            response = self.client.get(
                reverse('stations:readings_api', kwargs={'code': 'BHAR'})
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['source'], 'telemetry')
        self.assertEqual(response.json()['readings'][0]['solar'], 12)
        get_estimates.assert_not_called()

    @patch('stations.weather.requests.get')
    def test_weather_estimates_use_forecast_and_station_capacities(self, get):
        cache.delete('open_meteo_energy_estimate_v2_BHAR')
        cache.delete('open_meteo_live_horizon_BHAR')
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        get.return_value.raise_for_status.return_value = None
        get.return_value.json.return_value = {
            'hourly': {
                'time': [
                    (start + timedelta(hours=hour)).strftime('%Y-%m-%dT%H:%M')
                    for hour in range(24)
                ],
                'temperature_2m': [-20.0] * 24,
                'wind_speed_10m': [3.0, 7.5, 12.0, 25.0] * 6,
                'shortwave_radiation': [0.0, 500.0, 1000.0, 2000.0] * 6,
                'precipitation_probability': [0, 20, 40, 60] * 6,
                'cloud_cover': [0, 25, 50, 75] * 6,
                'weather_code': [0, 2, 3, 71] * 6,
            }
        }

        readings = get_estimated_readings(self.station)

        self.assertEqual(len(readings), 24)
        self.assertEqual(readings[0]['solar'], 0)
        self.assertEqual(readings[1]['solar'], 20)
        self.assertEqual(readings[2]['solar'], 40)
        self.assertEqual(readings[3]['solar'], 40)
        self.assertEqual(readings[0]['wind'], 0)
        self.assertEqual(readings[1]['wind'], 7.5)
        self.assertEqual(readings[2]['wind'], 60)
        self.assertEqual(readings[3]['wind'], 0)
        self.assertEqual(readings[1]['wind_speed_ms'], 7.5)
        self.assertEqual(readings[2]['irradiance_wm2'], 1000)
        self.assertEqual(readings[3]['precipitation_probability_pct'], 60)
        self.assertEqual(readings[3]['weather_code'], 71)
        self.assertEqual(get.call_args.kwargs['params']['wind_speed_unit'], 'ms')
        get.assert_called_once()

    @patch('stations.weather.requests.get')
    def test_force_refresh_bypasses_cached_weather_horizon(self, get):
        cache.delete('open_meteo_energy_estimate_v2_BHAR')
        cache.delete('open_meteo_live_horizon_BHAR')
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        get.return_value.raise_for_status.return_value = None
        get.return_value.json.return_value = {
            'hourly': {
                'time': [
                    (start + timedelta(hours=hour)).strftime('%Y-%m-%dT%H:%M')
                    for hour in range(24)
                ],
                'temperature_2m': [-20.0] * 24,
                'wind_speed_10m': [5.0] * 24,
                'shortwave_radiation': [100.0] * 24,
                'precipitation_probability': [10] * 24,
                'cloud_cover': [30] * 24,
                'weather_code': [2] * 24,
            }
        }

        get_estimated_readings(self.station)
        get_estimated_readings(self.station, force_refresh=True)

        self.assertEqual(get.call_count, 2)
