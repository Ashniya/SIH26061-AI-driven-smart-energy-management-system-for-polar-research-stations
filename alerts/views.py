"""alerts/views.py"""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST
from django.contrib import messages

from .models import Alert


@login_required
def alert_list(request):
    active_alerts = Alert.objects.filter(is_active=True).select_related('station')
    resolved_alerts = Alert.objects.filter(is_active=False).select_related('station')[:30]
    return render(request, 'alerts/alert_list.html', {
        'active_alerts': active_alerts,
        'resolved_alerts': resolved_alerts,
        'page_title': 'System Alerts',
    })


@login_required
@require_POST
def resolve_alert(request, pk):
    alert = get_object_or_404(Alert, pk=pk)
    alert.resolve(user=request.user)
    messages.success(request, f'Alert #{pk} resolved.')
    return redirect('alerts:list')
