"""Authentication backends for POLARGRID — email-primary login."""
from django.contrib.auth.backends import ModelBackend
from django.contrib.auth.models import User


class EmailOrUsernameAuthBackend(ModelBackend):
    """
    Authenticate using email address (primary) or username (fallback).
    Respects is_active_account flag on UserProfile.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        credential = username or kwargs.get('email', '')
        if not credential or not password:
            return None

        # 1. Try email match first (case-insensitive)
        user = User.objects.filter(email__iexact=credential).first()

        # 2. Fallback to username match
        if not user:
            user = User.objects.filter(username__iexact=credential).first()

        if not user:
            return None

        # 3. Verify password via Django hashing
        if not user.check_password(password):
            return None

        # 4. Standard Django active check
        if not self.user_can_authenticate(user):
            return None

        # 5. Check is_active_account flag on UserProfile (admin-controlled deactivation)
        try:
            if not user.profile.is_active_account:
                return None
        except Exception:
            pass  # No profile yet — allow (profile created on first login)

        return user
