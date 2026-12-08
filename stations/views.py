"""stations/views.py — Station list, detail, and live readings."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta

from .models import Station, EnergyReading
from .weather import WeatherAPIError, get_estimated_readings


@login_required
def station_list(request):
    profile = getattr(request.user, 'profile', None)
    is_station_operator = bool(
        profile
        and profile.role == 'station_operator'
        and not profile.is_administrator()
    )
    stations = Station.objects.all()
    if is_station_operator:
        allowed_codes = profile.get_allowed_station_codes()
        stations = stations.filter(code__in=allowed_codes) if allowed_codes else stations.none()

    context = {
        'stations': stations,
        'page_title': 'Polar Research Stations',
        'is_station_operator': is_station_operator,
    }
    return render(request, 'stations/station_list.html', context)


@login_required
def station_detail(request, code):
    station = get_object_or_404(Station, code=code.upper())
    profile = getattr(request.user, 'profile', None)
    if profile and profile.role == 'station_operator' and not profile.can_access_station(station.code):
        from django.contrib import messages
        primary = profile.primary_station_code
        if primary:
            messages.info(
                request,
                f'Access to {station.code} is restricted. Showing your assigned station ({primary}).',
            )
            return redirect('stations:detail', code=primary)
        messages.error(request, 'Your operator account has no assigned station. Contact an administrator.')
        return redirect('stations:list')

    recent_readings = station.readings.select_related('station')[:24]
    context = {
        'station': station,
        'recent_readings': recent_readings,
        'page_title': f'Station: {station.name}',
    }
    return render(request, 'stations/station_detail.html', context)


@login_required
def station_readings_api(request, code):
    """JSON endpoint for live chart data (last 24 h)."""
    station = get_object_or_404(Station, code=code.upper())
    profile = getattr(request.user, 'profile', None)
    if profile and profile.role == 'station_operator' and not profile.can_access_station(station.code):
        return JsonResponse({'error': 'Access denied for this station.'}, status=403)

    since = timezone.now() - timedelta(hours=24)
    readings = station.readings.filter(timestamp__gte=since).order_by('timestamp')
    force_forecast = request.GET.get('mode') == 'forecast'
    readings_list = list(readings) if not force_forecast else []
    only_weather_snapshots = bool(readings_list) and len(readings_list) < 12 and all(
        r.optimizer_mode.startswith(('open_meteo', 'milp_')) for r in readings_list
    )
    if readings_list and not only_weather_snapshots:
        data = [
            {
                'ts': r.timestamp.isoformat(),
                'solar': r.solar_output_kw,
                'wind': r.wind_output_kw,
                'diesel': r.diesel_output_kw,
                'load': r.total_load_kw,
                'soc': r.battery_soc_pct,
                'temp': r.ambient_temp_c,
            }
            for r in readings_list
        ]
        return JsonResponse({
            'station': station.code,
            'source': 'telemetry',
            'readings': data,
        })

    try:
        data = get_estimated_readings(
            station,
            force_refresh=force_forecast and request.GET.get('refresh') == '1',
        )
    except WeatherAPIError:
        return JsonResponse({
            'station': station.code,
            'source': 'unavailable',
            'error': 'Weather-based estimates are temporarily unavailable.',
            'readings': [],
        }, status=503)
    return JsonResponse({
        'station': station.code,
        'source': 'weather_estimate',
        'readings': data,
    })
