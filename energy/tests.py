"""Unit tests for energy app."""
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from django.utils import timezone

from accounts.models import UserProfile
from stations.models import Station, EnergyReading
from stations.weather import WeatherAPIError
from energy.models import OptimizationRun
from energy.services import get_dashboard_summary, run_optimization


class EnergyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='energyop', password='Password123!')
        self.station = Station.objects.create(
            name='Himadri Test Station',
            code='HIMA',
            region='arctic',
            latitude=78.9,
            longitude=11.9,
            solar_capacity_kw=30.0,
            wind_capacity_kw=30.0,
            diesel_capacity_kw=20.0,
            battery_capacity_kwh=200.0,
        )

    def test_dashboard_summary(self):
        summary = get_dashboard_summary(self.station)
        self.assertEqual(summary['station'], self.station)
        self.assertEqual(summary['battery_capacity_kwh'], 200.0)

    def test_dashboard_authenticated(self):
        self.client.login(username='energyop', password='Password123!')
        resp = self.client.get(reverse('energy:dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Himadri Test Station')

    def test_optimization_list_authenticated(self):
        self.client.login(username='energyop', password='Password123!')
        run = OptimizationRun.objects.create(
            station=self.station,
            status='success',
            objective_value=124.50,
            solve_time_s=0.25
        )
        resp = self.client.get(reverse('energy:optimization_list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '124.50')

    def test_health_check_endpoint(self):
        # Health check is public (no login required)
        resp = self.client.get('/health/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['status'], 'ok')

    def test_run_optimization_uses_live_weather_horizon(self):
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        horizon = [
            {
                'ts': (start + timedelta(hours=h)).isoformat(),
                'solar': 10.0,
                'wind': 15.0,
                'load': 40.0,
                'temp': -12.0,
                'wind_speed_ms': 9.0,
                'irradiance_wm2': 300.0,
            }
            for h in range(24)
        ]
        with patch('energy.services.get_live_weather_horizon', return_value=horizon):
            run = run_optimization(self.station)

        self.assertEqual(run.status, 'success')
        self.assertEqual(run.result_json['data_source'], 'open_meteo_live')
        self.assertTrue(len(run.result_json['schedule']) == 6)
        self.assertEqual(EnergyReading.objects.filter(station=self.station).count(), 1)
        reading = EnergyReading.objects.filter(station=self.station).first()
        self.assertEqual(reading.optimizer_mode, 'milp_open_meteo_live')

    def test_run_optimization_falls_back_when_weather_unavailable(self):
        with patch(
            'energy.services.get_live_weather_horizon',
            side_effect=WeatherAPIError('Offline'),
        ):
            run = run_optimization(self.station)

        self.assertEqual(run.status, 'success')
        self.assertEqual(run.result_json['data_source'], 'fallback_baseline')

    def test_sync_weather_endpoint_records_reading_for_operator(self):
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='HIMA',
        )
        self.client.login(username='energyop', password='Password123!')
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        horizon = [
            {
                'ts': (start + timedelta(hours=h)).isoformat(),
                'solar': 5.0,
                'wind': 20.0,
                'load': 45.0,
                'temp': -5.0,
                'wind_speed_ms': 10.5,
                'irradiance_wm2': 150.0,
            }
            for h in range(24)
        ]
        with patch('stations.weather.get_live_weather_horizon', return_value=horizon):
            resp = self.client.post(
                reverse('energy:sync_weather'),
                {'station_code': 'HIMA'},
            )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(EnergyReading.objects.filter(station=self.station).count(), 1)
        reading = EnergyReading.objects.get(station=self.station)
        self.assertEqual(reading.optimizer_mode, 'open_meteo_live')
        self.assertEqual(reading.ambient_temp_c, -5.0)

    def test_operator_can_accept_review_and_reject_optimization_plan(self):
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='HIMA',
        )
        run = OptimizationRun.objects.create(
            station=self.station,
            status='success',
            objective_value=110.0,
            renewable_fraction=0.75,
        )
        self.client.login(username='energyop', password='Password123!')

        # Mark under review
        resp = self.client.post(
            reverse('energy:review_optimization', kwargs={'run_id': run.pk}),
            {'action': 'review', 'review_notes': 'Checking blizzard margin'},
        )
        self.assertEqual(resp.status_code, 302)
        run.refresh_from_db()
        self.assertEqual(run.review_status, 'under_review')
        self.assertEqual(run.reviewed_by, self.user)
        self.assertIsNotNone(run.reviewed_at)
        self.assertEqual(run.review_notes, 'Checking blizzard margin')

        # Accept plan
        self.client.post(
            reverse('energy:review_optimization', kwargs={'run_id': run.pk}),
            {'action': 'accept', 'review_notes': 'Approved for 24h dispatch'},
        )
        run.refresh_from_db()
        self.assertEqual(run.review_status, 'accepted')
        self.assertEqual(run.review_notes, 'Approved for 24h dispatch')

        # Reject plan
        self.client.post(
            reverse('energy:review_optimization', kwargs={'run_id': run.pk}),
            {'action': 'reject', 'review_notes': 'Manual diesel reserve preferred'},
        )
        run.refresh_from_db()
        self.assertEqual(run.review_status, 'rejected')
        self.assertEqual(run.review_notes, 'Manual diesel reserve preferred')

    def test_viewer_cannot_review_optimization_plan(self):
        UserProfile.objects.create(user=self.user, role='viewer')
        run = OptimizationRun.objects.create(station=self.station, status='success')
        self.client.login(username='energyop', password='Password123!')

        resp = self.client.post(
            reverse('energy:review_optimization', kwargs={'run_id': run.pk}),
            {'action': 'accept'},
        )
        self.assertRedirects(resp, reverse('energy:researcher_dashboard'), fetch_redirect_response=False)
        run.refresh_from_db()
        self.assertEqual(run.review_status, 'pending_review')

    def test_operator_cannot_review_unassigned_station_plan(self):
        other_station = Station.objects.create(
            name='Maitri Station',
            code='MAIT',
            region='antarctic',
            latitude=-70.7,
            longitude=11.7,
        )
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='HIMA',
        )
        run = OptimizationRun.objects.create(station=other_station, status='success')
        self.client.login(username='energyop', password='Password123!')

        resp = self.client.post(
            reverse('energy:review_optimization', kwargs={'run_id': run.pk}),
            {'action': 'accept'},
        )
        self.assertEqual(resp.status_code, 302)
        run.refresh_from_db()
        self.assertEqual(run.review_status, 'pending_review')

    def test_devops_infrastructure_page_admin_only(self):
        # Non-admin operator is redirected away from devops page
        UserProfile.objects.create(
            user=self.user,
            role='station_operator',
            station_affiliation='HIMA',
        )
        self.client.login(username='energyop', password='Password123!')
        denied = self.client.get(reverse('energy:devops_infrastructure'))
        self.assertEqual(denied.status_code, 302)

        # Administrator sees the enhanced DevOps & Infrastructure Console
        admin_user = User.objects.create_superuser(username='devadmin', password='Password123!')
        UserProfile.objects.create(user=admin_user, role='administrator')
        self.client.login(username='devadmin', password='Password123!')
        resp = self.client.get(reverse('energy:devops_infrastructure'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'DevOps &amp; Infrastructure Console')
        self.assertContains(resp, 'Terraform AWS IaC')
        self.assertContains(resp, 'Docker Compose')
        self.assertContains(resp, 'Nagios Service Probes')
        self.assertContains(resp, 'id="health-alert-banner"')
        self.assertEqual(resp.context['devops_info']['docker_services'], ['web', 'db'])
        self.assertEqual(len(resp.context['devops_info']['ansible_plays']), 2)
