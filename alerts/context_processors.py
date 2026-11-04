"""alerts/context_processors.py — Inject active alert count into every template context."""
from .models import Alert


def active_alert_count(request):
    if request.user.is_authenticated:
        count = Alert.objects.filter(is_active=True).count()
        critical_count = Alert.objects.filter(is_active=True, severity='critical').count()
        return {
            'active_alert_count': count,
            'critical_alert_count': critical_count,
        }
    return {'active_alert_count': 0, 'critical_alert_count': 0}
