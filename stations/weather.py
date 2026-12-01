"""Weather-based energy estimates for stations without recent telemetry."""
import logging
import math
from datetime import datetime, timedelta, timezone

import requests
from django.core.cache import cache
from django.utils import timezone as django_timezone

logger = logging.getLogger(__name__)

OPEN_METEO_URL = 'https://api.open-meteo.com/v1/forecast'
WEATHER_CACHE_SECONDS = 15 * 60
FORECAST_HOURS = 24


class WeatherAPIError(Exception):
    """Raised when a usable Open-Meteo forecast cannot be obtained."""


def _estimate_wind_output(speed_ms, capacity_kw):
    if speed_ms < 3 or speed_ms >= 25:
        return 0.0
    if speed_ms >= 12:
        return capacity_kw
    return capacity_kw * ((speed_ms - 3) / 9) ** 3


def get_estimated_readings(station):
    """Return a cached 24-hour weather-based generation and demand outlook."""
    cache_key = f'open_meteo_energy_estimate_{station.code}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    params = {
        'latitude': float(station.latitude),
        'longitude': float(station.longitude),
        'hourly': 'temperature_2m,wind_speed_10m,shortwave_radiation',
        'forecast_days': 2,
        'timezone': 'UTC',
    }
    try:
        response = requests.get(OPEN_METEO_URL, params=params, timeout=8)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        logger.warning('Open-Meteo request failed for station %s: %s', station.code, exc)
        raise WeatherAPIError('Unable to retrieve a weather forecast.') from exc

    try:
        hourly = payload['hourly']
        times = hourly['time']
        temperatures = hourly['temperature_2m']
        wind_speeds = hourly['wind_speed_10m']
        irradiance = hourly['shortwave_radiation']
        if not (len(times) == len(temperatures) == len(wind_speeds) == len(irradiance)):
            raise ValueError('Hourly weather arrays have different lengths.')

        now = django_timezone.now()
        start = now.replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=FORECAST_HOURS)
        readings = []

        for timestamp, temp, speed, radiation in zip(
            times, temperatures, wind_speeds, irradiance
        ):
            if temp is None or speed is None or radiation is None:
                continue
            timestamp_dt = datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
            if not start <= timestamp_dt < end:
                continue

            wind_speed = float(speed)
            solar_output = min(
                float(station.solar_capacity_kw),
                max(0.0, float(station.solar_capacity_kw) * float(radiation) / 1000),
            )
            hour_of_day = timestamp_dt.hour
            modelled_load = 45.0 + 10.0 * math.sin(2 * math.pi * hour_of_day / 24)
            readings.append({
                'ts': timestamp_dt.isoformat(),
                'solar': round(solar_output, 2),
                'wind': round(
                    _estimate_wind_output(wind_speed, float(station.wind_capacity_kw)), 2
                ),
                'load': round(modelled_load, 2),
                'temp': float(temp),
            })
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
        logger.warning('Invalid Open-Meteo response for station %s: %s', station.code, exc)
        raise WeatherAPIError('Weather forecast data was incomplete or invalid.') from exc

    if len(readings) != FORECAST_HOURS:
        logger.warning(
            'Open-Meteo returned %d usable forecast hours for station %s',
            len(readings),
            station.code,
        )
        raise WeatherAPIError('Weather forecast did not contain a complete 24-hour outlook.')

    cache.set(cache_key, readings, WEATHER_CACHE_SECONDS)
    return readings
