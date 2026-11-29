"""stations/views.py — Station list, detail, and live readings."""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta

from .models import Station, EnergyReading


@login_required
def station_list(request):
    stations = Station.objects.all()
    context = {
        'stations': stations,
        'page_title': 'Polar Research Stations',
    }
    return render(request, 'stations/station_list.html', context)


@login_required
def station_detail(request, code):
    station = get_object_or_404(Station, code=code.upper())
    profile = getattr(request.user, 'profile', None)
    if profile and profile.role == 'station_operator' and not profile.can_access_station(station.code):
        from django.contrib import messages
        messages.error(request, f'Access denied: You are only authorized to view your assigned station ({profile.station_affiliation}).')
        primary = profile.primary_station_code
        return redirect('stations:detail', code=primary) if primary else redirect('stations:list')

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
    since = timezone.now() - timedelta(hours=24)
    readings = station.readings.filter(timestamp__gte=since).order_by('timestamp')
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
        for r in readings
    ]
    return JsonResponse({'station': station.code, 'readings': data})
