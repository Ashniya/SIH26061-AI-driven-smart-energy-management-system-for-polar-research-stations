"""Unit tests for forecasting app."""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from stations.models import Station
from forecasting.models import ForecastRun


class ForecastingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='forecaster', password='Password123!')
        self.station = Station.objects.create(
            name='Bharati Station',
            code='BHAR',
            region='antarctic',
            latitude=-69.4,
            longitude=76.1,
        )
        self.forecast = ForecastRun.objects.create(
            station=self.station,
            forecast_type='solar',
            horizon_hours=24,
            predictions_json=[10.5, 20.2, 35.1],
            mae=1.25,
            rmse=1.80,
            model_name='hybrid_ensemble'
        )

    def test_forecast_str(self):
        self.assertIn('Forecast [solar] BHAR', str(self.forecast))

    def test_forecast_views(self):
        self.client.login(username='forecaster', password='Password123!')
        resp_list = self.client.get(reverse('forecasting:list', kwargs={'station_code': 'BHAR'}))
        self.assertEqual(resp_list.status_code, 200)
        self.assertContains(resp_list, 'hybrid_ensemble')
        self.assertContains(resp_list, 'Weather, hour by hour')
        self.assertContains(resp_list, 'OPEN-METEO FORECAST')

        resp_detail = self.client.get(reverse('forecasting:detail', kwargs={'pk': self.forecast.pk}))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertContains(resp_detail, 'hybrid_ensemble')
