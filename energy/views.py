"""energy/views.py — Dashboard and optimization trigger."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages

from stations.models import Station
from .models import OptimizationRun
from .services import run_optimization, get_dashboard_summary


@login_required
def dashboard(request):
    """Main dashboard — show all stations' latest status."""
    stations = Station.objects.all()
    summaries = [get_dashboard_summary(s) for s in stations]
    recent_runs = OptimizationRun.objects.select_related('station').order_by('-started_at')[:10]
    return render(request, 'energy/dashboard.html', {
        'summaries': summaries,
        'recent_runs': recent_runs,
        'page_title': 'POLARGRID — Energy Dashboard',
    })


@login_required
def optimization_list(request):
    runs = OptimizationRun.objects.select_related('station').order_by('-started_at')[:50]
    return render(request, 'energy/optimization_list.html', {
        'runs': runs,
        'page_title': 'Optimisation History',
    })


@login_required
@require_POST
def trigger_optimization(request, station_code):
    """Trigger an optimisation run for a station (POST only)."""
    station = get_object_or_404(Station, code=station_code.upper())
    run = run_optimization(station)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'run_id': run.pk, 'status': run.status})
    if run.status == 'success':
        messages.success(request, f'Optimization run #{run.pk} completed successfully.')
    else:
        messages.error(request, f'Optimization run #{run.pk} failed: {run.error_message[:200]}')
    return redirect('energy:dashboard')


def health_check(request):
    """Simple health endpoint for Docker/Nagios probes (no auth required)."""
    return JsonResponse({'status': 'ok', 'service': 'polargrid'})
