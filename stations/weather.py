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


def _fetch_live_weather_horizon(station):
    """Fetch and parse a 24-hour Open-Meteo weather and energy horizon."""
    params = {
        'latitude': float(station.latitude),
        'longitude': float(station.longitude),
        'hourly': (
            'temperature_2m,wind_speed_10m,shortwave_radiation,'
            'precipitation_probability,cloud_cover,weather_code'
        ),
        'forecast_days': 2,
        'timezone': 'UTC',
        'wind_speed_unit': 'ms',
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
        precipitation = hourly['precipitation_probability']
        cloud_cover = hourly['cloud_cover']
        weather_codes = hourly['weather_code']
        if not (
            len(times) == len(temperatures) == len(wind_speeds) == len(irradiance)
            == len(precipitation) == len(cloud_cover) == len(weather_codes)
        ):
            raise ValueError('Hourly weather arrays have different lengths.')

        now = django_timezone.now()
        start = now.replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=FORECAST_HOURS)
        readings = []

        for timestamp, temp, speed, radiation, precipitation_pct, cloud_pct, weather_code in zip(
            times,
            temperatures,
            wind_speeds,
            irradiance,
            precipitation,
            cloud_cover,
            weather_codes,
        ):
            if temp is None or speed is None or radiation is None:
                continue
            timestamp_dt = datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
            if not start <= timestamp_dt < end:
                continue

            wind_speed = float(speed)
            irrad_val = max(0.0, float(radiation))
            solar_output = min(
                float(station.solar_capacity_kw),
                max(0.0, float(station.solar_capacity_kw) * irrad_val / 1000),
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
                'wind_speed_ms': round(wind_speed, 2),
                'irradiance_wm2': round(irrad_val, 2),
                'precipitation_probability_pct': precipitation_pct,
                'cloud_cover_pct': cloud_pct,
                'weather_code': weather_code,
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

    return readings


def get_live_weather_horizon(station, force_refresh=False):
    """Return a cached 24-hour weather horizon including raw wind speed and irradiance."""
    cache_key = f'open_meteo_live_horizon_{station.code}'
    if not force_refresh:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    horizon = _fetch_live_weather_horizon(station)
    cache.set(cache_key, horizon, WEATHER_CACHE_SECONDS)
    return horizon


def get_estimated_readings(station, force_refresh=False):
    """Return a cached 24-hour weather-based generation and demand outlook."""
    cache_key = f'open_meteo_energy_estimate_v2_{station.code}'
    cached = None if force_refresh else cache.get(cache_key)
    if cached is not None:
        return cached

    horizon = get_live_weather_horizon(station, force_refresh=force_refresh)
    readings = [
        {
            'ts': item['ts'],
            'solar': item['solar'],
            'wind': item['wind'],
            'load': item['load'],
            'temp': item['temp'],
            'wind_speed_ms': item['wind_speed_ms'],
            'irradiance_wm2': item['irradiance_wm2'],
            'precipitation_probability_pct': item['precipitation_probability_pct'],
            'cloud_cover_pct': item['cloud_cover_pct'],
            'weather_code': item['weather_code'],
        }
        for item in horizon
    ]
    cache.set(cache_key, readings, WEATHER_CACHE_SECONDS)
    return readings


def sync_station_live_reading(station, force_refresh=False):
    """Fetch live Open-Meteo weather and persist a current EnergyReading snapshot."""
    from .models import EnergyReading

    horizon = get_live_weather_horizon(station, force_refresh=force_refresh)
    current = horizon[0]
    solar_kw = float(current['solar'])
    wind_kw = float(current['wind'])
    load_kw = float(current['load'])
    renewable_kw = solar_kw + wind_kw

    latest_existing = station.readings.first()
    prev_soc = float(latest_existing.battery_soc_pct) if latest_existing else 72.0
    batt_cap = max(50.0, float(station.battery_capacity_kwh or 300.0))
    diesel_cap = max(0.0, float(station.diesel_capacity_kw or 0.0))

    net_kw = renewable_kw - load_kw
    if net_kw >= 0:
        # Surplus renewable charges battery (bounded by 50 kW charge rate and 95% SoC)
        battery_power_kw = min(net_kw, 50.0) if prev_soc < 95.0 else 0.0
        diesel_kw = 0.0
        next_soc = min(95.0, prev_soc + (battery_power_kw / batt_cap) * 100.0)
    else:
        deficit_kw = -net_kw
        available_discharge = min(deficit_kw, 50.0) if prev_soc > 25.0 else 0.0
        remaining_deficit = max(0.0, deficit_kw - available_discharge)
        diesel_kw = min(diesel_cap, remaining_deficit)
        battery_power_kw = -available_discharge
        next_soc = max(20.0, prev_soc - (available_discharge / batt_cap) * 100.0)

    total_gen_kw = round(solar_kw + wind_kw + diesel_kw, 2)
    reading = EnergyReading.objects.create(
        station=station,
        timestamp=django_timezone.now(),
        solar_output_kw=round(solar_kw, 2),
        wind_output_kw=round(wind_kw, 2),
        diesel_output_kw=round(diesel_kw, 2),
        total_generation_kw=total_gen_kw,
        total_load_kw=round(load_kw, 2),
        critical_load_kw=round(load_kw * 0.78, 2),
        battery_soc_pct=round(next_soc, 1),
        battery_power_kw=round(battery_power_kw, 2),
        ambient_temp_c=round(float(current['temp']), 1),
        wind_speed_ms=round(float(current['wind_speed_ms']), 1),
        solar_irradiance_wm2=round(float(current['irradiance_wm2']), 1),
        optimizer_mode='open_meteo_live',
    )
    return reading
