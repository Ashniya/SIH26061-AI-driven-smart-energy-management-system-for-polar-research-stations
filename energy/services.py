"""energy/services.py — Thin adapter wrapping polar_ems engine."""
import logging
import time
from datetime import datetime, timedelta, timezone as dt_timezone

from stations.models import Station, EnergyReading
from stations.weather import WeatherAPIError, get_live_weather_horizon
from .models import OptimizationRun

logger = logging.getLogger(__name__)


def _build_station_config(station: Station):
    """Construct a polar_ems StationConfig calibrated to a Django Station record."""
    from polar_ems.config import (
        BatteryConfig,
        GensetConfig,
        SolarPVConfig,
        StationConfig,
        WindConfig,
    )

    total_diesel = max(20.0, float(station.diesel_capacity_kw or 160.0))
    per_genset_kw = total_diesel / 2.0
    per_genset_min = round(per_genset_kw * 0.30, 2)

    return StationConfig(
        station_id=station.code,
        station_name=station.name,
        latitude=float(station.latitude),
        longitude=float(station.longitude),
        elevation_m=float(station.altitude_m or 0.0),
        gensets=[
            GensetConfig(name=f'{station.code}-DG1', rated_kw=per_genset_kw, min_kw=per_genset_min),
            GensetConfig(name=f'{station.code}-DG2', rated_kw=per_genset_kw, min_kw=per_genset_min),
        ],
        battery=BatteryConfig(
            nominal_capacity_kwh=max(50.0, float(station.battery_capacity_kwh or 300.0)),
        ),
        wind=WindConfig(
            rated_kw=max(0.0, float(station.wind_capacity_kw or 100.0)),
        ),
        solar=SolarPVConfig(
            peak_kw=max(0.0, float(station.solar_capacity_kw or 80.0)),
        ),
    )


def run_optimization(station: Station, config_override: dict | None = None) -> OptimizationRun:
    """Run the MILP optimizer for the given station using live weather when available."""
    run = OptimizationRun.objects.create(
        station=station,
        status='running',
        config_json=config_override or {},
        triggered_by='api',
    )
    t0 = time.monotonic()
    try:
        import numpy as np
        from polar_ems.optimizer.milp_solver import PolarMILPOptimizer
        from polar_ems.forecasting.forecaster import PolarForecaster

        horizon = 24
        now_utc = datetime.now(dt_timezone.utc)
        timestamps = []
        data_source = 'open_meteo_live'

        try:
            weather_horizon = get_live_weather_horizon(station)
            loads = [float(item['load']) for item in weather_horizon]
            wind_speeds = [float(item['wind_speed_ms']) for item in weather_horizon]
            irrads = [float(item['irradiance_wm2']) for item in weather_horizon]
            temps = [float(item['temp']) for item in weather_horizon]
            timestamps = [item['ts'] for item in weather_horizon]
        except WeatherAPIError:
            data_source = 'fallback_baseline'
            loads = [45.0 + 10.0 * float(np.sin(2 * np.pi * i / 24)) for i in range(horizon)]
            wind_speeds = [12.0 + 4.0 * float(np.cos(2 * np.pi * i / 12)) for i in range(horizon)]
            irrads = [
                max(0.0, 450.0 * float(np.sin(np.pi * (i - 6) / 12))) if 6 <= i <= 18 else 0.0
                for i in range(horizon)
            ]
            temps = [-18.0 + 5.0 * float(np.sin(2 * np.pi * (i - 9) / 24)) for i in range(horizon)]
            start_hr = now_utc.replace(minute=0, second=0, microsecond=0)
            timestamps = [(start_hr + timedelta(hours=i)).isoformat() for i in range(horizon)]

        station_cfg = _build_station_config(station)
        forecaster = PolarForecaster(station_cfg)
        fc = forecaster.forecast_horizon(
            current_hour=now_utc.hour,
            horizon_hours=horizon,
            past_loads=loads,
            forecast_temps=temps,
            forecast_wind_speeds=wind_speeds,
            forecast_irradiances=irrads,
        )

        latest_reading = station.readings.first()
        initial_soc = (
            max(0.25, min(0.90, float(latest_reading.battery_soc_pct) / 100.0))
            if latest_reading
            else 0.72
        )

        optimizer = PolarMILPOptimizer(station_cfg)
        result = optimizer.optimize_horizon(
            horizon_hours=horizon,
            initial_soc=initial_soc,
            initial_genset_states=[False, False],
            initial_run_hours=[0, 0],
            forecast_loads_kw=fc['forecast_load_kw'],
            forecast_pv_kw=fc['forecast_pv_kw'],
            forecast_wind_kw=fc['forecast_wind_kw'],
            forecast_wind_speeds=wind_speeds,
            ambient_temps_c=temps,
        )

        elapsed = time.monotonic() - t0
        fuel_liters = round(float(result.fuel_liters_total), 2)
        re_share_pct = round(float(result.renewable_share_pct), 2)
        est_cost_usd = round(fuel_liters * 1.50, 2)

        schedule = []
        for idx in range(0, horizon, 4):
            end_idx = min(horizon - 1, idx + 3)
            t_start = datetime.fromisoformat(timestamps[idx]).strftime('%H:%M')
            t_end = (datetime.fromisoformat(timestamps[end_idx]) + timedelta(hours=1)).strftime('%H:%M')
            batt_net = float(result.batt_charge_kw[idx]) - float(result.batt_discharge_kw[idx])
            diesel_kw = float(result.genset1_kw[idx]) + float(result.genset2_kw[idx])
            def_kw = float(result.deferrable_kw[idx])
            reserve_kw = float(fc['forecast_reserves_kw'][idx])
            load_kw = max(1.0, float(fc['forecast_load_kw'][idx]))
            schedule.append({
                'window': f'{t_start}–{t_end}',
                'batt_kw': round(batt_net, 1),
                'diesel_kw': round(diesel_kw, 1),
                'deferrable_kw': round(def_kw, 1),
                'reserve_pct': round((reserve_kw / load_kw) * 100.0, 0),
                'soc_pct': round(float(result.batt_soc[idx]) * 100.0, 1),
            })

        # Record current-hour dispatch snapshot into EnergyReading
        batt_kw_0 = float(result.batt_charge_kw[0]) - float(result.batt_discharge_kw[0])
        diesel_kw_0 = float(result.genset1_kw[0]) + float(result.genset2_kw[0])
        pv_kw_0 = float(fc['forecast_pv_kw'][0])
        wind_kw_0 = float(fc['forecast_wind_kw'][0])
        load_kw_0 = float(fc['forecast_load_kw'][0])
        EnergyReading.objects.create(
            station=station,
            timestamp=now_utc,
            solar_output_kw=round(pv_kw_0, 2),
            wind_output_kw=round(wind_kw_0, 2),
            diesel_output_kw=round(diesel_kw_0, 2),
            total_generation_kw=round(pv_kw_0 + wind_kw_0 + diesel_kw_0, 2),
            total_load_kw=round(load_kw_0, 2),
            critical_load_kw=round(load_kw_0 * 0.78, 2),
            battery_soc_pct=round(float(result.batt_soc[0]) * 100.0, 1),
            battery_power_kw=round(batt_kw_0, 2),
            ambient_temp_c=round(temps[0], 1),
            wind_speed_ms=round(wind_speeds[0], 1),
            solar_irradiance_wm2=round(irrads[0], 1),
            optimizer_mode=f'milp_{data_source}',
            cost_usd_hr=round(est_cost_usd / horizon, 2),
        )

        run.status = 'success' if result.success else 'failed'
        run.objective_value = est_cost_usd
        run.solve_time_s = elapsed
        run.renewable_fraction = round(re_share_pct / 100.0, 4)
        run.result_json = {
            'data_source': data_source,
            'total_fuel_consumed_liters': fuel_liters,
            'baseline_fuel_liters': round(float(result.baseline_fuel_liters), 2),
            'fuel_saved_liters': round(float(result.fuel_saved_liters), 2),
            'fuel_saved_pct': round(float(result.fuel_saved_pct), 1),
            'co2_avoided_kg': round(float(result.co2_avoided_kg), 1),
            'diesel_off_hours': int(result.diesel_off_hours),
            'renewable_fraction': round(re_share_pct / 100.0, 4),
            'renewable_share_pct': re_share_pct,
            'solve_status': result.status_message,
            'total_cost_usd': est_cost_usd,
            'schedule': schedule,
        }
        run.finished_at = datetime.now(dt_timezone.utc)
        run.save()
        logger.info(
            'Optimization run #%d (%s) succeeded in %.2fs',
            run.pk,
            data_source,
            elapsed,
        )

    except Exception as exc:  # noqa: BLE001
        run.status = 'failed'
        run.error_message = str(exc)
        run.finished_at = datetime.now(dt_timezone.utc)
        run.save()
        logger.exception("Optimization run #%d failed: %s", run.pk, exc)

    return run


def get_dashboard_summary(station: Station) -> dict:
    """Return lightweight summary dict for the dashboard."""
    latest = station.readings.first()
    recent_runs = station.optimization_runs.filter(status='success')[:5]

    return {
        'station': station,
        'latest_reading': latest,
        'recent_runs': list(recent_runs),
        'renewable_fraction': station.renewable_fraction,
        'battery_capacity_kwh': station.battery_capacity_kwh,
    }
