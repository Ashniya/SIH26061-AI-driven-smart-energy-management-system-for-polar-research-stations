"""Accounts tests."""
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from django.test import override_settings
from .models import UserProfile


class AccountsURLTests(TestCase):
    def test_login_url_resolves(self):
        url = reverse('accounts:login')
        self.assertEqual(url, '/accounts/login/')

    def test_profile_url_resolves(self):
        url = reverse('accounts:profile')
        self.assertEqual(url, '/accounts/profile/')


class LoginViewTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username='testoperator', password='testpass123'
        )
        UserProfile.objects.create(user=self.user, role='station_operator')

    def test_login_page_returns_200(self):
        response = self.client.get(reverse('accounts:login'))
        self.assertEqual(response.status_code, 200)

    @override_settings(GOOGLE_OAUTH_CLIENT_ID='', GOOGLE_OAUTH_CLIENT_SECRET='')
    def test_google_oauth_requires_credentials(self):
        response = self.client.get(reverse('accounts:google_oauth_redirect'))
        self.assertRedirects(
            response,
            reverse('accounts:login'),
            fetch_redirect_response=False,
        )

        login_page = self.client.get(reverse('accounts:login'))
        self.assertContains(login_page, 'Google sign-in is not configured')
        self.assertNotContains(login_page, 'accounts/google/oauth/')

    @override_settings(
        GOOGLE_OAUTH_CLIENT_ID='test-client-id.apps.googleusercontent.com',
        GOOGLE_OAUTH_CLIENT_SECRET='test-client-secret',
    )
    def test_google_oauth_redirect_includes_configured_client_id(self):
        response = self.client.get(reverse('accounts:google_oauth_redirect'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(
            'client_id=test-client-id.apps.googleusercontent.com',
            response['Location'],
        )

    def test_login_with_valid_credentials(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'testoperator',
            'password': 'testpass123',
        })
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, '/energy/operator/', fetch_redirect_response=False)

    def test_login_with_invalid_credentials(self):
        response = self.client.post(reverse('accounts:login'), {
            'username': 'testoperator',
            'password': 'wrongpassword',
        })
        self.assertEqual(response.status_code, 200)

    def test_logout_requires_post(self):
        self.client.login(username='testoperator', password='testpass123')
        response = self.client.get(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 405)

    def test_logout_via_post(self):
        self.client.login(username='testoperator', password='testpass123')
        response = self.client.post(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 302)

    def test_profile_requires_login(self):
        response = self.client.get(reverse('accounts:profile'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response['Location'])

    def test_csrf_middleware_enabled(self):
        from django.conf import settings
        self.assertIn('django.middleware.csrf.CsrfViewMiddleware', settings.MIDDLEWARE)


class UserProfileModelTests(TestCase):
    def test_create_profile(self):
        user = User.objects.create_user(username='demo', password='demo123')
        profile = UserProfile.objects.create(user=user, role='administrator')
        self.assertTrue(profile.is_administrator())
        self.assertTrue(profile.is_operator())

    def test_viewer_role(self):
        user = User.objects.create_user(username='viewer1', password='pass123')
        profile = UserProfile.objects.create(user=user, role='viewer')
        self.assertFalse(profile.is_administrator())
        self.assertFalse(profile.is_operator())

    def test_superuser_is_admin(self):
        user = User.objects.create_superuser(username='superadmin', password='pass123')
        profile = UserProfile.objects.create(user=user, role='viewer')
        self.assertTrue(profile.is_administrator())
