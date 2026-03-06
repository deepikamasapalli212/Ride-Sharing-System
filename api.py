from datetime import datetime
import hashlib
import math
from flask import jsonify, render_template_string, request

from matching import match_driver_for_rider
from models import Driver, Rider, state
from pricing import compute_price
from routing import ensure_node, solve_route

RIDE_TYPE_MULTIPLIERS = {
    "bike": 0.75,
    "auto": 0.9,
    "cab": 1.15,
}

RIDE_TYPE_LABELS = {
    "bike": "Bike",
    "auto": "Auto",
    "cab": "Cab",
}

UI_HTML = """
<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\">
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
  <title>Ride Sharing System</title>
  <style>
    :root {
      --bg: #f7f7f8;
      --surface: #fff;
      --ink: #111827;
      --muted: #6b7280;
      --brand: #111;
      --accent: #16a34a;
      --line: #e5e7eb;
      --ok-bg: #ecfdf3;
      --ok-ink: #166534;
      --err-bg: #fef2f2;
      --err-ink: #991b1b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: linear-gradient(180deg, #0b0b0b 0 180px, var(--bg) 180px 100%);
      color: var(--ink);
      font-family: Segoe UI, Tahoma, sans-serif;
    }
    .wrap { max-width: 1120px; margin: 0 auto; padding: 20px 14px 28px; }
    .hero h1 { color: #fff; margin: 0; font-size: 30px; }
    .hero p { color: #d1d5db; margin: 6px 0 14px; }

    .stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
    .stat { background: rgba(255,255,255,0.1); color: #fff; border: 1px solid rgba(255,255,255,0.15); border-radius: 12px; padding: 10px; }
    .k { font-size: 12px; opacity: .9; }
    .v { font-size: 20px; font-weight: 700; margin-top: 2px; }

    .notice { border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; font-size: 14px; }
    .notice.ok { background: var(--ok-bg); color: var(--ok-ink); border: 1px solid #bbf7d0; }
    .notice.error { background: var(--err-bg); color: var(--err-ink); border: 1px solid #fecaca; }

    .layout { display: grid; grid-template-columns: 390px 1fr; gap: 12px; }
    .panel { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; box-shadow: 0 10px 26px rgba(17,24,39,.06); overflow: hidden; }
    .panel h3 { margin: 0; padding: 12px 14px; border-bottom: 1px solid var(--line); font-size: 15px; background: #fafafa; }
    .body { padding: 12px 14px; }

    .stack { display: grid; gap: 9px; }
    .row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .estimate {
      border: 1px solid #d1fae5;
      background: #f0fdf4;
      border-radius: 10px;
      padding: 10px;
      font-size: 13px;
    }
    .estimate .line { color: #166534; margin: 4px 0; }
    .estimate .muted { color: #6b7280; }

    input, button, select { width: 100%; padding: 10px; border-radius: 10px; border: 1px solid #d1d5db; font-size: 14px; }
    button { background: var(--brand); color: #fff; border-color: var(--brand); cursor: pointer; font-weight: 600; }
    button.secondary { background: var(--accent); border-color: var(--accent); }

    .cards { display: grid; gap: 12px; }
    .trip-card { border: 1px solid var(--line); border-radius: 12px; padding: 12px; }
    .title { margin: 0 0 8px; font-size: 15px; font-weight: 700; }
    .meta { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 8px; font-size: 13px; }
    .chip { display:inline-block; border:1px solid #cbd5e1; border-radius:999px; font-size:12px; padding:3px 8px; margin-right:6px; color:#334155; }

    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid #eef2f7; }
    th { color: var(--muted); background: #fcfcfd; }

    @media (max-width: 940px) {
      .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .layout { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"hero\">
      <h1>Ride Sharing System</h1>
      <p>Use any pickup/drop place name. New places are added automatically.</p>
    </div>

    <div class=\"stats\">
      <div class=\"stat\"><div class=\"k\">Drivers</div><div class=\"v\">{{ driver_count }}</div></div>
      <div class=\"stat\"><div class=\"k\">Available</div><div class=\"v\">{{ available_count }}</div></div>
      <div class=\"stat\"><div class=\"k\">Riders</div><div class=\"v\">{{ rider_count }}</div></div>
      <div class=\"stat\"><div class=\"k\">Completed Trips</div><div class=\"v\">{{ trip_count }}</div></div>
    </div>

    {% if notice %}<div class=\"notice {{ notice_status }}\">{{ notice }}</div>{% endif %}

    <div class=\"layout\">
      <div class=\"panel\">
        <h3>Actions</h3>
        <div class=\"body stack\">
          <form method=\"post\" action=\"/ui/seed_city\">
            <button type=\"submit\">Load Starter Place Network</button>
          </form>

          <form method=\"post\" action=\"/ui/add_driver\" class=\"stack\">
            <div class=\"title\">Add Driver</div>
            <input name=\"name\" placeholder=\"Driver name\" required>
            <div class=\"row2\">
              <input id=\"driver_place\" list=\"places_list\" name=\"node\" placeholder=\"Driver location (any place)\" required>
              <input name=\"rating\" placeholder=\"Rating (4.8)\">
            </div>
            <button type=\"submit\">Create Driver</button>
          </form>

          <form method=\"post\" action=\"/ui/book_ride\" class=\"stack\">
            <div class=\"title\">Book Ride (User App)</div>
            <input name=\"rider_name\" placeholder=\"Your name\" required>
            <div class=\"row2\">
              <input id=\"pickup_place\" list=\"places_list\" name=\"pickup_place\" placeholder=\"Pickup (any place)\" required>
              <input id=\"destination_node\" list=\"places_list\" name=\"destination_node\" placeholder=\"Drop (any place)\" required>
            </div>
            <select id=\"ride_type\" name=\"ride_type\" required>
              <option value=\"bike\">Bike</option>
              <option value=\"auto\">Auto</option>
              <option value=\"cab\" selected>Cab</option>
            </select>
            <div class=\"estimate\" id=\"estimate_box\">
              <div class=\"line\"><strong>Fare:</strong> <span id=\"est_fare\">Select route</span></div>
              <div class=\"line\"><strong>ETA:</strong> <span id=\"est_eta\">-</span></div>
              <div class=\"line\"><strong>Distance:</strong> <span id=\"est_distance\">-</span></div>
              <div class=\"line muted\" id=\"est_note\">Type pickup, drop and ride type to see estimate.</div>
            </div>
            <button type=\"submit\">Confirm Booking</button>
          </form>

          <form method=\"post\" action=\"/ui/complete_latest\">
            <button class=\"secondary\" type=\"submit\">Complete Current Ride</button>
          </form>

          <datalist id=\"places_list\">
            {% for p in places %}<option value=\"{{ p }}\"></option>{% endfor %}
          </datalist>
        </div>
      </div>

      <div class=\"cards\">
        <div class=\"panel\">
          <h3>Latest Booking</h3>
          <div class=\"body\">
            {% if last_quote %}
            <div class=\"trip-card\">
              <div class=\"title\">{{ last_quote.ride_type_label }} booked for {{ last_quote.rider_name }}</div>
              <div class=\"meta\">
                <div><strong>Driver:</strong> {{ last_quote.driver_name }}</div>
                <div><strong>ETA:</strong> {{ last_quote.eta_minutes }} min</div>
                <div><strong>Fare:</strong> INR {{ '%.2f'|format(last_quote.estimated_fare) }}</div>
                <div><strong>Distance:</strong> {{ last_quote.trip_distance_km }} km</div>
              </div>
              <p><span class=\"chip\">Pickup: {{ last_quote.pickup_node }}</span><span class=\"chip\">Drop: {{ last_quote.destination_node }}</span><span class=\"chip\">Surge x{{ last_quote.surge_multiplier }}</span></p>
              <p><strong>Route:</strong> {{ last_quote.trip_route | join(' -> ') }}</p>
            </div>
            {% else %}
              <p>No ride booked yet.</p>
            {% endif %}
          </div>
        </div>

        <div class=\"panel\">
          <h3>Latest Completed Trip</h3>
          <div class=\"body\">
            {% if last_trip %}
              <div class=\"trip-card\">
                <div class=\"title\">Trip completed at {{ last_trip.timestamp }}</div>
                <div class=\"meta\">
                  <div><strong>Ride Type:</strong> {{ last_trip.ride_type_label }}</div>
                  <div><strong>Fare:</strong> INR {{ '%.2f'|format(last_trip.fare) }}</div>
                  <div><strong>Total Distance:</strong> {{ last_trip.total_km }} km</div>
                  <div><strong>Driver ID:</strong> #{{ last_trip.driver_id }}</div>
                </div>
              </div>
            {% else %}
              <p>No completed trips yet.</p>
            {% endif %}
          </div>
        </div>

        <div class=\"panel\">
          <h3>Driver Fleet</h3>
          <div class=\"body\">
            <table>
              <thead><tr><th>ID</th><th>Name</th><th>Location</th><th>Rating</th><th>Status</th></tr></thead>
              <tbody>
                {% for d in drivers %}
                <tr>
                  <td>{{ d.driver_id }}</td>
                  <td>{{ d.name }}</td>
                  <td>{{ d.node }}</td>
                  <td>{{ d.rating }}</td>
                  <td>{{ 'Available' if d.available else 'On Trip' }}</td>
                </tr>
                {% else %}
                <tr><td colspan=\"5\">No drivers added.</td></tr>
                {% endfor %}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  </div>
  <script>
    let suggestTimer;
    async function refreshPlaceSuggestions() {
      const datalist = document.getElementById("places_list");
      if (!datalist) return;
      const inputs = ["driver_place", "pickup_place", "destination_node"]
        .map((id) => document.getElementById(id))
        .filter(Boolean);
      const query = inputs.map((el) => (el.value || "").trim()).sort((a, b) => b.length - a.length)[0] || "";
      if (query.length < 1) return;

      try {
        const res = await fetch(`/places/suggest?q=${encodeURIComponent(query)}&limit=10`);
        const payload = await res.json();
        if (!res.ok || !Array.isArray(payload.suggestions)) return;
        datalist.innerHTML = payload.suggestions.map((name) => `<option value="${name}"></option>`).join("");
      } catch (e) {}
    }

    function scheduleSuggestions() {
      clearTimeout(suggestTimer);
      suggestTimer = setTimeout(refreshPlaceSuggestions, 120);
    }

    async function updateEstimate() {
      const pickup = document.getElementById("pickup_place")?.value || "";
      const drop = document.getElementById("destination_node")?.value || "";
      const rideType = document.getElementById("ride_type")?.value || "cab";
      const fareEl = document.getElementById("est_fare");
      const etaEl = document.getElementById("est_eta");
      const distEl = document.getElementById("est_distance");
      const noteEl = document.getElementById("est_note");
      if (!fareEl || !etaEl || !distEl || !noteEl) return;

      if (!pickup || !drop) {
        fareEl.textContent = "Select route";
        etaEl.textContent = "-";
        distEl.textContent = "-";
        noteEl.textContent = "Type pickup, drop and ride type to see estimate.";
        return;
      }

      try {
        const qs = new URLSearchParams({ pickup_place: pickup, destination_node: drop, ride_type: rideType });
        const res = await fetch(`/fare_estimate?${qs.toString()}`);
        const payload = await res.json();
        if (!res.ok) {
          fareEl.textContent = "-";
          etaEl.textContent = "-";
          distEl.textContent = "-";
          noteEl.textContent = payload.error || "Estimate unavailable.";
          return;
        }
        fareEl.textContent = `INR ${payload.estimated_fare.toFixed(2)} (${payload.ride_type_label})`;
        etaEl.textContent = `${payload.eta_minutes} min`;
        distEl.textContent = `${payload.trip_distance_km} km`;
        noteEl.textContent = `Nearby driver: ${payload.driver_name} | Surge x${payload.surge_multiplier}`;
      } catch (e) {
        fareEl.textContent = "-";
        etaEl.textContent = "-";
        distEl.textContent = "-";
        noteEl.textContent = "Estimate unavailable right now.";
      }
    }

    document.addEventListener("DOMContentLoaded", () => {
      const ids = ["driver_place", "pickup_place", "destination_node", "ride_type"];
      ids.forEach((id) => {
        const el = document.getElementById(id);
        if (el) {
          el.addEventListener("change", updateEstimate);
          el.addEventListener("input", updateEstimate);
          if (id !== "ride_type") {
            el.addEventListener("input", scheduleSuggestions);
            el.addEventListener("focus", scheduleSuggestions);
          }
        }
      });
      updateEstimate();
    });
  </script>
</body>
</html>
"""


def normalize_ride_type(value: str | None) -> str:
    ride_type = (value or "cab").strip().lower()
    return ride_type if ride_type in RIDE_TYPE_MULTIPLIERS else "cab"


def clean_place_name(value: str | None) -> str | None:
    if not value:
        return None
    normalized = " ".join(value.strip().split())
    if not normalized:
        return None
    return normalized.title()


def find_existing_place(value: str | None) -> str | None:
    cleaned = clean_place_name(value)
    if not cleaned:
        return None
    key = cleaned.casefold()
    for place in state.locations.keys():
        if place.casefold() == key:
            return place
    return None


def create_place_if_missing(place_name: str) -> tuple[str, bool]:
    existing = find_existing_place(place_name)
    if existing:
        return existing, False

    # Deterministic pseudo-coordinates so any typed place can be used.
    digest = int(hashlib.sha256(place_name.casefold().encode("utf-8")).hexdigest()[:16], 16)
    x = ((digest % 2000) - 1000) / 10.0
    y = (((digest >> 11) % 2000) - 1000) / 10.0

    neighbors = []
    for name, (nx, ny) in state.locations.items():
        dist = math.hypot(x - nx, y - ny)
        neighbors.append((dist, name))
    neighbors.sort(key=lambda item: item[0])

    ensure_node(state.graph, place_name)
    state.locations[place_name] = (x, y)

    for dist, neighbor in neighbors[:3]:
        # Synthetic but stable road weight in km.
        weight = round(max(3.0, (dist * 1.8) + 4.0), 1)
        state.graph[place_name].append((neighbor, weight))
        ensure_node(state.graph, neighbor)
        state.graph[neighbor].append((place_name, weight))

    return place_name, True


def resolve_place(value: str | None, auto_create: bool = True) -> tuple[str | None, bool]:
    existing = find_existing_place(value)
    if existing:
        return existing, False

    cleaned = clean_place_name(value)
    if not cleaned or not auto_create:
        return None, False

    return create_place_if_missing(cleaned)


def suggest_places(query: str, limit: int = 8) -> list[str]:
    cleaned = clean_place_name(query)
    if not cleaned:
        return sorted(state.locations.keys())[:limit]

    q = cleaned.casefold()
    scored = []
    for place in state.locations.keys():
        p = place.casefold()
        if p.startswith(q):
            score = 0
        elif q in p:
            score = 1
        else:
            tokens = p.split()
            if any(tok.startswith(q) for tok in tokens):
                score = 2
            else:
                continue
        scored.append((score, len(place), place))

    scored.sort(key=lambda x: (x[0], x[1], x[2]))
    return [place for _, _, place in scored[:limit]]


def seed_city_service() -> tuple[dict, int]:
    sample_nodes = {
        "Siddipet": (0, 0),
        "Charminar": (22, -3),
        "Hitech City": (30, 4),
        "Secunderabad": (24, 8),
        "Warangal": (60, 20),
        "Vijayawada": (120, -10),
        "Bengaluru": (70, -120),
        "Chennai": (125, -145),
        "Mumbai": (-95, -35),
        "Pune": (-80, -60),
        "Delhi": (-20, 120),
        "Kolkata": (180, 70),
    }

    sample_edges = [
        ("Siddipet", "Secunderabad", 62.0),
        ("Secunderabad", "Charminar", 12.0),
        ("Secunderabad", "Hitech City", 18.0),
        ("Siddipet", "Warangal", 95.0),
        ("Warangal", "Vijayawada", 240.0),
        ("Vijayawada", "Chennai", 455.0),
        ("Vijayawada", "Bengaluru", 660.0),
        ("Bengaluru", "Chennai", 350.0),
        ("Mumbai", "Pune", 150.0),
        ("Mumbai", "Bengaluru", 980.0),
        ("Delhi", "Mumbai", 1420.0),
        ("Delhi", "Kolkata", 1530.0),
    ]

    state.locations.clear()
    state.graph.clear()
    state.drivers.clear()
    state.riders.clear()
    state.trip_history.clear()
    state.driver_counter = 0
    state.rider_counter = 0
    state.last_quote = None
    state.last_trip = None
    state.active_ride = None

    for node, coord in sample_nodes.items():
        state.locations[node] = coord
        ensure_node(state.graph, node)

    for u, v, w in sample_edges:
        state.graph[u].append((v, w))
        state.graph[v].append((u, w))

    return {"message": "Starter network loaded. You can now type any new place name too."}, 200


def add_driver_service(data: dict) -> tuple[dict, int]:
    place, created = resolve_place(data.get("node"), auto_create=True)
    if not place:
        return {"error": "Invalid driver location."}, 400

    state.driver_counter += 1
    driver = Driver(
        driver_id=state.driver_counter,
        name=(data.get("name") or "Driver").strip(),
        node=place,
        rating=float(data.get("rating", 4.8) or 4.8),
    )
    state.drivers[driver.driver_id] = driver

    msg = f"Driver {driver.name} added at {place}."
    if created:
        msg += " New place was auto-added to the map."
    return {"message": msg}, 201


def create_rider_for_booking(name: str, pickup: str) -> Rider:
    state.rider_counter += 1
    rider = Rider(rider_id=state.rider_counter, name=name.strip(), node=pickup)
    state.riders[rider.rider_id] = rider
    return rider


def estimate_fare_service(data: dict) -> tuple[dict, int]:
    pickup, _ = resolve_place(data.get("pickup_place"), auto_create=False)
    destination, _ = resolve_place(data.get("destination_node") or data.get("drop_place"), auto_create=False)
    ride_type = normalize_ride_type(data.get("ride_type"))
    algorithm = "astar"

    if not pickup:
        return {"error": "Select pickup from suggestions or enter full place name."}, 400
    if not destination:
        return {"error": "Select drop from suggestions or enter full place name."}, 400
    if pickup == destination:
        return {"error": "Pickup and drop cannot be the same."}, 400
    if not any(d.available for d in state.drivers.values()):
        return {"error": "No drivers available right now."}, 404

    temp_rider = Rider(rider_id=0, name="Estimate", node=pickup)
    matched = match_driver_for_rider(state, temp_rider, destination, algorithm=algorithm)
    if not matched:
        return {"error": "No route/driver available for selected places."}, 404

    driver, eta_min, _, _, trip_km = matched
    available_supply = sum(1 for d in state.drivers.values() if d.available)
    base_fare, surge = compute_price(trip_km, demand=1, supply=available_supply)
    fare = round(base_fare * RIDE_TYPE_MULTIPLIERS[ride_type], 2)

    return {
        "pickup_node": pickup,
        "destination_node": destination,
        "ride_type": ride_type,
        "ride_type_label": RIDE_TYPE_LABELS[ride_type],
        "estimated_fare": fare,
        "eta_minutes": eta_min,
        "trip_distance_km": round(trip_km, 2),
        "driver_name": driver.name,
        "surge_multiplier": surge,
    }, 200


def request_ride_service(data: dict) -> tuple[dict, int]:
    destination, _ = resolve_place(data.get("destination_node") or data.get("drop_place"), auto_create=True)
    pickup, _ = resolve_place(data.get("pickup_place"), auto_create=True)
    ride_type = normalize_ride_type(data.get("ride_type"))
    algorithm = "astar"

    if not destination:
        return {"error": "Invalid drop location."}, 400
    if pickup and pickup == destination:
        return {"error": "Pickup and drop cannot be the same."}, 400

    if data.get("rider_id"):
        rider_id = int(data["rider_id"])
        if rider_id not in state.riders:
            return {"error": "Rider not found."}, 404
        rider = state.riders[rider_id]
    else:
        if not pickup:
            return {"error": "Invalid pickup location."}, 400
        rider_name = (data.get("rider_name") or "Guest Rider").strip()
        rider = create_rider_for_booking(rider_name, pickup)

    matched = match_driver_for_rider(state, rider, destination, algorithm=algorithm)
    if not matched:
        return {"error": "No available driver for this route."}, 404

    driver, eta_min, pickup_path, trip_path, trip_km = matched
    available_supply = sum(1 for d in state.drivers.values() if d.available)
    base_fare, surge = compute_price(trip_km, demand=1, supply=available_supply)
    fare = round(base_fare * RIDE_TYPE_MULTIPLIERS[ride_type], 2)

    driver.available = False

    quote = {
        "driver_id": driver.driver_id,
        "driver_name": driver.name,
        "rider_id": rider.rider_id,
        "rider_name": rider.name,
        "pickup_node": rider.node,
        "destination_node": destination,
        "eta_minutes": eta_min,
        "pickup_route": pickup_path,
        "trip_route": trip_path,
        "trip_distance_km": round(trip_km, 2),
        "surge_multiplier": surge,
        "estimated_fare": fare,
        "ride_type": ride_type,
        "ride_type_label": RIDE_TYPE_LABELS[ride_type],
    }
    state.last_quote = quote
    state.active_ride = {
        "driver_id": driver.driver_id,
        "rider_id": rider.rider_id,
        "destination_node": destination,
        "ride_type": ride_type,
        "algorithm": algorithm,
    }

    return {
        "message": (
            f"{RIDE_TYPE_LABELS[ride_type]} booked from {rider.node} to {destination}. "
            f"Driver {driver.name} arriving in {eta_min} min."
        ),
        "quote": quote,
    }, 200


def simulate_trip_service(data: dict) -> tuple[dict, int]:
    driver_id = int(data["driver_id"])
    rider_id = int(data["rider_id"])
    destination, _ = resolve_place(data.get("destination_node") or data.get("drop_place"), auto_create=True)
    ride_type = normalize_ride_type(data.get("ride_type"))
    algorithm = (data.get("algorithm") or "astar").lower()

    if not destination:
        return {"error": "Invalid drop location."}, 400
    if driver_id not in state.drivers:
        return {"error": "Driver not found."}, 404
    if rider_id not in state.riders:
        return {"error": "Rider not found."}, 404

    driver = state.drivers[driver_id]
    rider = state.riders[rider_id]

    to_pickup_km, pickup_path = solve_route(state.graph, state.locations, driver.node, rider.node, algorithm)
    trip_km, trip_path = solve_route(state.graph, state.locations, rider.node, destination, algorithm)
    if float("inf") in (to_pickup_km, trip_km):
        return {"error": "No route available for trip completion."}, 400

    available_supply = max(1, sum(1 for d in state.drivers.values() if d.available))
    base_fare, surge = compute_price(trip_km, demand=1, supply=available_supply)
    fare = round(base_fare * RIDE_TYPE_MULTIPLIERS[ride_type], 2)

    driver.node = destination
    driver.available = True
    rider.node = destination

    trip_record = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "driver_id": driver_id,
        "rider_id": rider_id,
        "pickup_path": pickup_path,
        "trip_path": trip_path,
        "total_km": round(to_pickup_km + trip_km, 2),
        "fare": fare,
        "surge_multiplier": surge,
        "ride_type": ride_type,
        "ride_type_label": RIDE_TYPE_LABELS[ride_type],
    }
    state.trip_history.append(trip_record)
    state.last_trip = trip_record
    state.active_ride = None

    return {
        "message": (
            f"{RIDE_TYPE_LABELS[ride_type]} trip completed. "
            f"Total {trip_record['total_km']} km, fare INR {fare:.2f}."
        ),
        "trip": trip_record,
    }, 200


def complete_latest_trip_service() -> tuple[dict, int]:
    if not state.active_ride:
        return {"error": "No active ride to complete."}, 400
    return simulate_trip_service(state.active_ride)


def get_state_payload() -> dict:
    return {
        "drivers": [d.__dict__ for d in state.drivers.values()],
        "riders": [r.__dict__ for r in state.riders.values()],
        "nodes": state.locations,
        "trip_history_count": len(state.trip_history),
        "last_quote": state.last_quote,
        "last_trip": state.last_trip,
    }


def render_ui():
    available_count = sum(1 for d in state.drivers.values() if d.available)
    places = sorted(state.locations.keys())
    return render_template_string(
        UI_HTML,
        notice=state.last_notice,
        notice_status=state.last_status,
        driver_count=len(state.drivers),
        rider_count=len(state.riders),
        available_count=available_count,
        trip_count=len(state.trip_history),
        drivers=list(state.drivers.values()),
        last_quote=state.last_quote,
        last_trip=state.last_trip,
        places=places,
    )


def set_notice(payload: dict, code: int) -> None:
    if code >= 400:
        state.last_notice = payload.get("error", "Action failed.")
        state.last_status = "error"
    else:
        state.last_notice = payload.get("message", "Action completed.")
        state.last_status = "ok"


def register_routes(app):
    @app.get("/")
    def home_ui():
        return render_ui()

    @app.get("/api")
    def api_home():
        return jsonify(
            {
                "project": "Ride Sharing System",
                "ui": "GET /",
                "endpoints": {
                    "seed_city": "POST /seed_city",
                    "add_driver": "POST /drivers",
                    "place_suggestions": "GET /places/suggest?q=<text>",
                    "fare_estimate": "GET /fare_estimate or POST /rides/estimate",
                    "book_ride": "POST /rides/request",
                    "simulate_trip": "POST /rides/simulate",
                    "state": "GET /state",
                },
            }
        )

    @app.post("/ui/seed_city")
    def ui_seed_city():
        payload, code = seed_city_service()
        set_notice(payload, code)
        return render_ui(), code

    @app.post("/ui/add_driver")
    def ui_add_driver():
        payload, code = add_driver_service(request.form.to_dict())
        set_notice(payload, code)
        return render_ui(), code

    @app.post("/ui/book_ride")
    def ui_book_ride():
        payload, code = request_ride_service(request.form.to_dict())
        set_notice(payload, code)
        return render_ui(), code

    @app.post("/ui/complete_latest")
    def ui_complete_latest():
        payload, code = complete_latest_trip_service()
        set_notice(payload, code)
        return render_ui(), code

    @app.post("/seed_city")
    def seed_city():
        payload, code = seed_city_service()
        return jsonify(payload), code

    @app.post("/drivers")
    def add_driver():
        payload, code = add_driver_service(request.get_json(force=True))
        return jsonify(payload), code

    @app.get("/places/suggest")
    def places_suggest():
        query = request.args.get("q", "")
        limit = int(request.args.get("limit", "8"))
        limit = max(1, min(20, limit))
        return jsonify({"query": query, "suggestions": suggest_places(query, limit=limit)})

    @app.get("/fare_estimate")
    def fare_estimate():
        payload, code = estimate_fare_service(request.args.to_dict())
        return jsonify(payload), code

    @app.post("/rides/estimate")
    def estimate_ride():
        payload, code = estimate_fare_service(request.get_json(force=True))
        return jsonify(payload), code

    @app.post("/rides/request")
    def request_ride():
        payload, code = request_ride_service(request.get_json(force=True))
        return jsonify(payload), code

    @app.post("/rides/simulate")
    def simulate_trip():
        payload, code = simulate_trip_service(request.get_json(force=True))
        return jsonify(payload), code

    @app.get("/state")
    def get_state():
        return jsonify(get_state_payload())
