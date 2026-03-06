from datetime import datetime

AVERAGE_SPEED_KMPH = 30.0
BASE_FARE = 40.0
PER_KM_FARE = 12.0


def compute_eta_minutes(distance_km: float, traffic_multiplier: float = 1.15) -> int:
    hours = (distance_km / AVERAGE_SPEED_KMPH) * traffic_multiplier
    return max(1, int(round(hours * 60)))


def surge_multiplier(demand: int, supply: int, timestamp: datetime | None = None) -> float:
    now = timestamp or datetime.now()
    ratio_boost = max(0.0, (demand - supply) / max(1, supply))
    peak_boost = 0.20 if now.hour in {8, 9, 18, 19, 20} else 0.0
    surge = 1.0 + (0.7 * ratio_boost) + peak_boost
    return min(3.0, round(surge, 2))


def compute_price(trip_km: float, demand: int, supply: int) -> tuple[float, float]:
    mult = surge_multiplier(demand, supply)
    fare = (BASE_FARE + (trip_km * PER_KM_FARE)) * mult
    return round(fare, 2), mult
