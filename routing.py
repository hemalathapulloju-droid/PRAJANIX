"""Delivery route optimisation: nearest-neighbour construction followed by 2-opt local search
on great-circle distances. This is a deterministic optimisation algorithm (nothing to train)."""
from complaints.geo import haversine_m


def _dist(a, b):
    return haversine_m(a[0], a[1], b[0], b[1])


def route_length(start, pts):
    total, cur = 0.0, start
    for p in pts:
        total += _dist(cur, p)
        cur = p
    return total


def optimise(start, stops):
    """start: (lat, lon). stops: list of dicts with 'lat','lon'. Returns (ordered_stops, metres, naive_metres)."""
    if not stops:
        return [], 0.0, 0.0
    pts = [(float(s["lat"]), float(s["lon"])) for s in stops]
    naive = route_length(start, pts)
    remaining, order, cur = list(range(len(stops))), [], start
    while remaining:
        nxt = min(remaining, key=lambda i: _dist(cur, pts[i]))
        order.append(nxt)
        remaining.remove(nxt)
        cur = pts[nxt]
    improved = True
    while improved and len(order) > 2:
        improved = False
        for i in range(len(order) - 1):
            for j in range(i + 1, len(order)):
                cand = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                if route_length(start, [pts[k] for k in cand]) + 1e-6 < route_length(start, [pts[k] for k in order]):
                    order, improved = cand, True
    best = route_length(start, [pts[k] for k in order])
    return [stops[k] for k in order], best, naive
