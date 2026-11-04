"""energy/services.py — Thin adapter wrapping polar_ems engine."""
import logging
import time
from datetime import datetime, timezone as dt_timezone

from stations.models import Station, EnergyReading
from .models import OptimizationRun

logger = logging.getLogger(__name__)


def run_optimization(station: Station, config_override: dict | None = None) -> OptimizationRun:
    """Run the MILP optimizer for the given station and persist results."""
    run = OptimizationRun.objects.create(
        station=station,
        status='running',
        config_json=config_override or {},
        triggered_by='api',
    )
    t0 = time.monotonic()
    try:
        from polar_ems.config import MicrogridConfig
        from polar_ems.optimizer.milp import MILPOptimizer

        cfg = MicrogridConfig.from_station(
            solar_cap=station.solar_capacity_kw,
            wind_cap=station.wind_capacity_kw,
            diesel_cap=station.diesel_capacity_kw,
            battery_cap=station.battery_capacity_kwh,
        )
        if config_override:
            for k, v in config_override.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)

        optimizer = MILPOptimizer(cfg)
        result = optimizer.solve()

        elapsed = time.monotonic() - t0
        run.status = 'success'
        run.objective_value = getattr(result, 'objective_value', None)
        run.solve_time_s = elapsed
        run.renewable_fraction = getattr(result, 'renewable_fraction', None)
        run.result_json = result.to_dict() if hasattr(result, 'to_dict') else {}
        run.finished_at = datetime.now(dt_timezone.utc)
        run.save()
        logger.info("Optimization run #%d succeeded in %.2fs", run.pk, elapsed)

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
