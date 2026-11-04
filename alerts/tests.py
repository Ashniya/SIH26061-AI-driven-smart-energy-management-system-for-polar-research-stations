"""Unit tests for alerts app."""
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from stations.models import Station
from alerts.models import Alert


class AlertTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alertuser', password='Password123!')
        self.station = Station.objects.create(
            name='Maitri Station',
            code='MAIT',
            region='antarctic',
            latitude=-70.7,
            longitude=11.7,
        )
        self.alert = Alert.objects.create(
            station=self.station,
            severity='critical',
            category='battery_low',
            title='Battery Depletion Alert',
            message='State of charge dropped below 15% during blizzards.'
        )

    def test_alert_str_and_resolve(self):
        self.assertIn('[CRITICAL]', str(self.alert))
        self.assertTrue(self.alert.is_active)
        self.alert.resolve(user=self.user)
        self.assertFalse(self.alert.is_active)
        self.assertEqual(self.alert.resolved_by, self.user)

    def test_alert_list_view(self):
        self.client.login(username='alertuser', password='Password123!')
        resp = self.client.get(reverse('alerts:list'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Battery Depletion Alert')

    def test_resolve_alert_view(self):
        self.client.login(username='alertuser', password='Password123!')
        resp = self.client.post(reverse('alerts:resolve', kwargs={'pk': self.alert.pk}))
        self.assertEqual(resp.status_code, 302)
        self.alert.refresh_from_db()
        self.assertFalse(self.alert.is_active)
