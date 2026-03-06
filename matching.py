import heapq

from pricing import compute_eta_minutes
from routing import solve_route


def match_driver_for_rider(state, rider, destination_node: str, algorithm: str = "dijkstra"):
    candidates = []

    for driver in state.drivers.values():
        if not driver.available:
            continue

        to_pickup_km, pickup_path = solve_route(state.graph, state.locations, driver.node, rider.node, algorithm)
        if to_pickup_km == float("inf"):
            continue

        trip_km, trip_path = solve_route(state.graph, state.locations, rider.node, destination_node, algorithm)
        if trip_km == float("inf"):
            continue

        eta = compute_eta_minutes(to_pickup_km)
        heapq.heappush(
            candidates,
            (to_pickup_km, -driver.rating, eta, driver.driver_id, pickup_path, trip_path, trip_km),
        )

    if not candidates:
        return None

    _, _, eta, driver_id, pickup_path, trip_path, trip_km = heapq.heappop(candidates)
    return state.drivers[driver_id], eta, pickup_path, trip_path, trip_km
