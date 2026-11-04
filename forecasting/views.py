"""forecasting/views.py"""
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404

from stations.models import Station
from .models import ForecastRun


@login_required
def forecast_list(request, station_code):
    station = get_object_or_404(Station, code=station_code.upper())
    forecasts = station.forecasts.all()[:20]
    return render(request, 'forecasting/forecast_list.html', {
        'station': station,
        'forecasts': forecasts,
        'page_title': f'Forecasts — {station.name}',
    })


@login_required
def forecast_detail(request, pk):
    forecast = get_object_or_404(ForecastRun, pk=pk)
    return render(request, 'forecasting/forecast_detail.html', {
        'forecast': forecast,
        'page_title': f'Forecast #{pk}',
    })
