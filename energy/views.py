"""energy/views.py — Dashboard and optimization trigger."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib import messages
from forecasting.models import ForecastRun
from alerts.models import Alert
from django.contrib.auth.models import User
from django.conf import settings
import json
import os
from pathlib import Path

from stations.models import Station, EnergyReading
from .models import OptimizationRun
from .services import run_optimization, get_dashboard_summary


@login_required
def dashboard(request):
    """Main dashboard — role-based routing."""
    try:
        profile = request.user.profile
        if profile.is_administrator() or request.user.is_superuser:
            return redirect('energy:admin_dashboard')
        elif profile.is_operator():
            primary = profile.primary_station_code
            if primary:
                return redirect(f'/energy/operator/?station={primary}')
            return redirect('energy:operator_dashboard')
        else:
            return redirect('energy:researcher_dashboard')
    except AttributeError:
        pass
    # Fallback: original dashboard
    stations = Station.objects.all()
    summaries = [get_dashboard_summary(s) for s in stations]
    recent_runs = OptimizationRun.objects.select_related('station').order_by('-started_at')[:10]
    return render(request, 'energy/dashboard.html', {
        'summaries': summaries, 'recent_runs': recent_runs,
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
    """Trigger an optimisation run for a station (POST only; Operator/Admin role and station assignment enforced)."""
    try:
        profile = request.user.profile
        can_optimize = profile.is_operator() or request.user.is_superuser
    except AttributeError:
        profile = None
        can_optimize = request.user.is_superuser
    if not can_optimize:
        messages.error(request, 'Permission denied: Researchers have read-only access and cannot trigger optimizations.')
        return redirect('energy:researcher_dashboard')

    station = get_object_or_404(Station, code=station_code.upper())
    if profile and not profile.can_access_station(station.code):
        messages.error(request, f'Access denied: You are not authorized to optimize station {station.name}.')
        primary = profile.primary_station_code
        return redirect(f'/energy/operator/?station={primary}' if primary else 'energy:operator_dashboard')

    run = run_optimization(station)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'run_id': run.pk, 'status': run.status})
    if run.status == 'success':
        messages.success(request, f'Optimization run #{run.pk} completed successfully.')
    else:
        messages.error(request, f'Optimization run #{run.pk} failed: {run.error_message[:200]}')
    return redirect(f'/energy/operator/?station={station.code}')


def health_check(request):
    """Simple health endpoint for Docker/Nagios probes (no auth required)."""
    return JsonResponse({'status': 'ok', 'service': 'polargrid'})


@login_required
def operator_dashboard(request):
    """Operator dashboard — single station focus (Operator/Admin role and station assignment enforced)."""
    try:
        profile = request.user.profile
        is_op = profile.is_operator() or request.user.is_superuser
    except AttributeError:
        profile = None
        is_op = request.user.is_superuser
    if not is_op:
        messages.warning(request, 'Operator Dashboard is restricted to Station Operators and Administrators. Showing Researcher View.')
        return redirect('energy:researcher_dashboard')

    is_admin = profile.is_administrator() if profile else request.user.is_superuser
    all_stations = Station.objects.all()

    if not is_admin and profile:
        allowed_codes = profile.get_allowed_station_codes() or []
        accessible_stations = all_stations.filter(code__in=allowed_codes)
        requested_code = request.GET.get('station', '').upper()
        if requested_code and not profile.can_access_station(requested_code):
            messages.error(request, f'Access denied: You are not authorized to access station {requested_code}. Redirecting to your assigned station.')
            primary = profile.primary_station_code or (allowed_codes[0] if allowed_codes else 'MAIT')
            return redirect(f'/energy/operator/?station={primary}')
        if not requested_code:
            primary = profile.primary_station_code or (allowed_codes[0] if allowed_codes else 'MAIT')
            return redirect(f'/energy/operator/?station={primary}')
        station_code = requested_code
    else:
        accessible_stations = all_stations
        requested_code = request.GET.get('station', '').upper()
        station_code = requested_code if requested_code else (all_stations.first().code if all_stations.exists() else 'MAIT')

    try:
        active_station = Station.objects.get(code=station_code.upper())
    except Station.DoesNotExist:
        active_station = accessible_stations.first() or all_stations.first()

    readings = list(active_station.readings.order_by('-timestamp')[:24]) if active_station else []
    latest = readings[0] if readings else None
    recent_runs = list(active_station.optimization_runs.order_by('-started_at')[:5]) if active_station else []
    forecast = active_station.forecasts.first() if active_station else None
    active_alerts = list(Alert.objects.filter(is_active=True, station=active_station)) if active_station else []

    can_switch_stations = is_admin or (accessible_stations.count() > 1)

    return render(request, 'energy/operator_dashboard.html', {
        'stations': accessible_stations,
        'all_stations': all_stations,
        'active_station': active_station,
        'can_switch_stations': can_switch_stations,
        'latest_reading': latest,
        'recent_readings': readings,
        'recent_runs': recent_runs,
        'forecast': forecast,
        'active_alerts': active_alerts,
        'page_title': f'{active_station.name if active_station else "Station"} — Operator Dashboard',
    })


@login_required
def researcher_dashboard(request):
    """Researcher/viewer read-only dashboard."""
    stations = Station.objects.all()
    summaries = [get_dashboard_summary(s) for s in stations]
    ablation_data = {}
    ablation_path = Path(settings.BASE_DIR) / 'results' / 'ablation_results.json'
    if ablation_path.exists():
        try:
            with open(ablation_path, 'r') as f:
                ablation_data = json.load(f)
        except Exception:
            pass
    all_runs = OptimizationRun.objects.select_related('station').order_by('-started_at')[:20]
    all_forecasts = ForecastRun.objects.select_related('station').order_by('-created_at')[:10]
    return render(request, 'energy/researcher_dashboard.html', {
        'stations': stations,
        'summaries': summaries,
        'ablation_data': ablation_data,
        'all_runs': all_runs,
        'all_forecasts': all_forecasts,
        'page_title': 'Researcher & Viewer Dashboard',
    })


@login_required
def admin_dashboard(request):
    """Administrator dashboard — global fleet command."""
    try:
        profile = request.user.profile
        is_admin = profile.is_administrator() or request.user.is_superuser
    except AttributeError:
        is_admin = request.user.is_superuser
    if not is_admin:
        return redirect('energy:dashboard')

    stations = Station.objects.all()
    summaries = [get_dashboard_summary(s) for s in stations]
    recent_runs = OptimizationRun.objects.select_related('station').order_by('-started_at')[:10]
    active_alerts = Alert.objects.filter(is_active=True).select_related('station')
    all_alerts = Alert.objects.select_related('station').order_by('-raised_at')[:20]
    all_users = User.objects.select_related('profile').all()

    # Load ablation results for scenario comparison
    ablation_data = {}
    ablation_path = Path(settings.BASE_DIR) / 'results' / 'ablation_results.json'
    if ablation_path.exists():
        try:
            with open(ablation_path, 'r') as f:
                ablation_data = json.load(f)
        except Exception:
            pass

    # Read DevOps config files (actual content, not fake status)
    devops_info = {}
    import re

    # Docker Compose services
    compose_path = Path(settings.BASE_DIR) / 'docker-compose.yml'
    if compose_path.exists():
        devops_info['docker_compose_exists'] = True
        try:
            content = compose_path.read_text()
            services = re.findall(r'^  (\w+):\s*$', content, re.MULTILINE)
            devops_info['docker_services'] = services
        except Exception:
            devops_info['docker_services'] = []

    # Terraform info
    tf_path = Path(settings.BASE_DIR) / 'terraform' / 'main.tf'
    if tf_path.exists():
        devops_info['terraform_exists'] = True
        try:
            content = tf_path.read_text()
            resources = re.findall(r'^resource "(\w+)" "(\w+)"', content, re.MULTILINE)
            devops_info['terraform_resources'] = resources
        except Exception:
            devops_info['terraform_resources'] = []

    # Ansible playbook info
    ansible_path = Path(settings.BASE_DIR) / 'ansible' / 'site.yml'
    if ansible_path.exists():
        devops_info['ansible_exists'] = True
        try:
            content = ansible_path.read_text()
            plays = re.findall(r'- name: (.+)', content)
            devops_info['ansible_plays'] = plays
        except Exception:
            devops_info['ansible_plays'] = []

    # Nagios service checks
    nagios_svc = Path(settings.BASE_DIR) / 'monitoring' / 'nagios' / 'services.cfg'
    if nagios_svc.exists():
        devops_info['nagios_exists'] = True
        try:
            content = nagios_svc.read_text()
            svc_descs = re.findall(r'service_description\s+(.+)', content)
            devops_info['nagios_services'] = svc_descs
        except Exception:
            devops_info['nagios_services'] = []

    # Compute fleet KPIs from latest readings
    total_gen = sum(
        s['latest_reading'].total_generation_kw for s in summaries if s.get('latest_reading')
    )
    total_load = sum(
        s['latest_reading'].total_load_kw for s in summaries if s.get('latest_reading')
    )
    avg_soc = sum(
        s['latest_reading'].battery_soc_pct for s in summaries if s.get('latest_reading')
    ) / max(1, len([s for s in summaries if s.get('latest_reading')]))
    avg_re = sum(
        s.get('renewable_fraction', 0) for s in summaries
    ) / max(1, len(summaries)) * 100

    return render(request, 'energy/admin_dashboard.html', {
        'stations': stations,
        'summaries': summaries,
        'recent_runs': recent_runs,
        'active_alerts': active_alerts,
        'all_alerts': all_alerts,
        'all_users': all_users,
        'ablation_data': ablation_data,
        'devops_info': devops_info,
        'total_gen': round(total_gen, 1),
        'total_load': round(total_load, 1),
        'avg_soc': round(avg_soc, 1),
        'avg_re': round(avg_re, 1),
        'active_alert_count_admin': active_alerts.count(),
        'page_title': 'POLARGRID — Administrator Dashboard',
    })


def landing_page(request):
    """Modern public landing page with interactive station carousel."""
    stations = Station.objects.all()
    summaries = [get_dashboard_summary(s) for s in stations] if stations.exists() else []
    return render(request, 'landing.html', {
        'stations': stations,
        'summaries': summaries,
        'page_title': 'POLARGRID — AI-Driven Polar Research Energy Management',
    })

