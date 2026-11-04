"""Unit tests for energy app."""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from stations.models import Station
from energy.models import OptimizationRun
from energy.services import get_dashboard_summary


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
