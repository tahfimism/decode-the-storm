"""Online delivery scheduler for SkyFleet.

At a dock, compare singles and pairs by expected reward over a full trip.
In flight, re-simulate the remaining stops and landing on each observation.
Only the first command of a predicted route is ever executed.
"""

from collections import Counter
from math import asin, atan2, ceil, cos, hypot, pi, sin, sqrt

from skyfleet.helpers import (
    CHARGE_RATE_PER_TICK, DELIVERY_RADIUS, DIST_DRAIN_COEFF, DRONE_SPECS,
    HOVER_DRAIN, HUB_DOCK_RADIUS, STORM_BATTERY_MULT, STORM_SPEED_MULT,
    STORM_WIND_COUPLING, WEIGHT_DRAIN_COEFF, WIND_DRIFT_FACTOR,
    segment_intersects_circle,
)

PRIORITY = {"CRITICAL": 4, "URGENT": 2, "STANDARD": 1}
# Observations are rounded to 0.001, storm radii to 0.01.
DOCK = HUB_DOCK_RADIUS - 0.02
DROP = DELIVERY_RADIUS - 0.02
HORIZON = 72             # bound the flight search, even in a headwind
ENDGAME = 38            # stop reserving drones for future orders
MIN_RATE = 6            # weighted reward per tick, before the endgame
HOLD_LIMIT = 14         # shorter than the NFZ warning window
LAUNCH_MARGIN = 4


def dist(a, b):
    return hypot(a["x"] - b["x"], a["y"] - b["y"])


def reward(order, tick, pickup):
    """In weighted reward units, with the 700 on-time points normalized to 1."""
    value = order["base_reward"] * PRIORITY.get(order["priority"], 1)
    if order["perishable"]:
        first = order["first_loaded_tick"]
        age = tick - (pickup if first is None else first)
        value *= max(0.35, 1 - age * order["decay_rate"])
    slack = order["deadline_tick"] - tick
    if slack < 0:
        return value * (225 / 700)
    if order["priority"] != "STANDARD":
        value *= 1 + (60 / 700) * slack / max(1, order["deadline_tick"] - order["spawn_tick"])
    return value


def inside(x, y, circles):
    for cx, cy, radius in circles:
        dx, dy = cx - x, cy - y
        if dx * dx + dy * dy <= radius * radius:
            return True
    return False


def collision(x, y, nx, ny, circles):
    for circle in circles:
        cx, cy, r = circle
        if cx < x - r and cx < nx - r or cx > x + r and cx > nx + r:
            continue
        if cy < y - r and cy < ny - r or cy > y + r and cy > ny + r:
            continue
        if segment_intersects_circle(x, y, nx, ny, cx, cy, r):
            return circle
    return None


def reflect(x, v, size):
    if x < 0:
        return -x, abs(v)
    if x > size:
        return 2 * size - x, -abs(v)
    return x, v


class Airspace:
    """Relative tick forecasts shared by all drones and all trial itineraries."""

    def __init__(self, state, warnings):
        now = state["tick"]
        self.size = state["map_size"]
        self.left = state["max_ticks"] - now
        self.wind = []
        self.storms = [[] for _ in range(HORIZON + 1)]
        self.zones = [[] for _ in range(HORIZON + 1)]
        changes = {w["tick"]: w for w in state["wind_forecast"]}
        wind = state["wind"]
        for t in range(HORIZON + 1):
            wind = changes.get(now + t, wind)
            self.wind.append((wind["vx"] * WIND_DRIFT_FACTOR, wind["vy"] * WIND_DRIFT_FACTOR))
        self.max_drift = max(hypot(wx, wy) for wx, wy in self.wind)
        self.active = []
        for z in state["no_fly_zones"]:
            # Clear the zone before activation, including stationary delivery ticks.
            start = max(0, z["start_tick"] - now - 2)
            end = min(HORIZON, z["end_tick"] - now)
            circle = (z["x"], z["y"], z["radius"] + 0.1)
            if z["start_tick"] <= now:
                self.active.append(circle)
            for t in range(start, end + 1):
                self.zones[t].append(circle)
        for s in state["storms"]:
            x, y, vx, vy = s["x"], s["y"], s["vx"], s["vy"]
            if s["surge_status"] == "WARNING":
                warnings.setdefault(s["id"], now + 10)
            elif s["surge_status"] == "CALM":
                warnings.pop(s["id"], None)
            start = warnings.get(s["id"], now - 5)
            for t in range(HORIZON + 1):
                if t:
                    wx, wy = self.wind[t]
                    coupling = STORM_WIND_COUPLING / WIND_DRIFT_FACTOR
                    x, vx = reflect(x + vx + coupling * wx, vx, self.size)
                    y, vy = reflect(y + vy + coupling * wy, vy, self.size)
                # Surge end isn't observable. Hold the peak until updated.
                ramp = min(1, max(0, (now + t - start) / 5))
                radius = s["base_radius"] + ramp * (s["target_radius"] - s["base_radius"])
                self.storms[t].append((x, y, (radius if t else s["radius"]) + 0.02))

    def trace(self, spec, x, y, t, goal, radius, weight, limit, obstacle=None, side=0):
        """Fly directly or follow one tangent around the blocking circle.

        Return (finish time, energy, x, y, first command) and the first hazard.
        Every step includes wind, map clipping and exact segment intersection.
        """
        tx, ty = goal["x"], goal["y"]
        speed = spec["max_speed"]
        base = spec["base_drain"] + WEIGHT_DRAIN_COEFF * weight
        first = hazard = None
        energy = 0
        while hypot(tx - x, ty - y) > radius:
            if t >= limit or t >= HORIZON:
                return None, hazard
            storms = self.storms[t]
            wx, wy = self.wind[t]
            v = speed * STORM_SPEED_MULT if inside(x, y, storms) else speed
            # Aim for the near edge of the arrival disk from the wind-shifted start.
            dx, dy = tx - x - wx, ty - y - wy
            distance = hypot(dx, dy)
            needed = distance - radius + 0.05
            scale = min(v, needed) / distance if needed > 0 else 0
            ax, ay = dx * scale, dy * scale
            if obstacle:
                cx, cy, r = obstacle
                if segment_intersects_circle(x, y, tx, ty, cx, cy, r + 1):
                    d = hypot(cx - x, cy - y)
                    angle = atan2(cy - y, cx - x) + side * asin(min(1, (r + 3) / max(0.01, d)))
                    ux, uy = cos(angle), sin(angle)
                    along = ux * wx + uy * wy
                    cross = wx * uy - wy * ux
                    if abs(cross) <= v:
                        step = along + sqrt(max(0, v * v - cross * cross))
                        ax, ay = ux * step - wx, uy * step - wy
                else:
                    obstacle = None
            mx, my = x + ax, y + ay
            if not (0 <= mx <= self.size and 0 <= my <= self.size):
                mx, my = max(0, min(self.size, mx)), max(0, min(self.size, my))
            nx, ny = mx + wx, my + wy
            if not (0 <= nx <= self.size and 0 <= ny <= self.size):
                nx, ny = max(0, min(self.size, nx)), max(0, min(self.size, ny))
            blocked = self.zones[t] and collision(x, y, nx, ny, self.zones[t])
            if blocked:
                return None, blocked
            storm = collision(x, y, nx, ny, storms)
            drain = base + DIST_DRAIN_COEFF * hypot(nx - x, ny - y)
            if storm:
                drain *= STORM_BATTERY_MULT
                if not hazard:
                    hazard = storm
            energy += drain
            if first is None:
                first = (mx, my, drain, (goal["id"], obstacle, side) if obstacle else None)
            x, y = nx, ny
            t += 1
        return (t, energy, x, y, first), hazard

    def flight(self, spec, x, y, t, goal, radius, weight, limit=HORIZON, previous=None):
        args = spec, x, y, t, goal, radius, weight, limit
        best, hazard = self.trace(*args)
        turns = []
        if hazard:
            cx, cy, r = hazard
            if hypot(goal["x"] - cx, goal["y"] - cy) > r + 2 and hypot(x - cx, y - cy) > r:
                turns = [(hazard, -1), (hazard, 1)]
        # A moving circle can change the apparent tangent abruptly. Recheck
        # the previous steering choice against today's wind and hazards too.
        if previous and previous[0] == goal["id"]:
            turns.append(previous[1:])
        for obstacle, side in turns:
            alt, _ = self.trace(*args, obstacle, side)
            if alt and (not best or alt[0] + alt[1] / 6 < best[0] + best[1] / 6):
                best = alt
        return best


class SkyFleetController:
    def __init__(self, config):
        self.warnings = {}
        self.turns = {}
        self.destinations = {}
        self.scans = {}
        self.seen = set()
        self.demand = Counter()
        self.bases = {d["id"]: min(config["hubs"], key=lambda h: dist(d, h))["id"]
                      for d in config["drones"]}

    def select_fleet(self, config):
        hubs = config["hubs"]
        budget = config["fleet_budget"]
        limit = config["max_fleet_size"]
        heavy_cost = DRONE_SPECS["HEAVY"]["cost"]
        runner_cost = DRONE_SPECS["RUNNER"]["cost"]
        scout_cost = DRONE_SPECS["SCOUT"]["cost"]
        # Enumerate the tiny integer knapsack. Value the first few specialists
        # highly, then favor the faster aircraft for throughput.
        best = 0
        fleet = []
        for heavy in range(min(limit, budget // heavy_cost) + 1):
            remaining = budget - heavy * heavy_cost
            for runner in range(min(limit - heavy, remaining // runner_cost) + 1):
                scout = min(limit - heavy - runner, (remaining - runner * runner_cost) // scout_cost)
                merit = (0.85 * heavy + 1.1 * runner + 0.74 * scout
                         + 0.73 * min(heavy, 2) + 0.65 * min(heavy, 1)
                         + 0.5 * min(scout, 1) + 0.22 * min(runner, len(hubs))
                         + 0.23 * min(scout, len(hubs)))
                if merit > best:
                    best = merit
                    fleet = ["HEAVY"] * heavy + ["RUNNER"] * runner + ["SCOUT"] * scout
        draft = []
        counts = {h["id"]: 0 for h in hubs}
        zones = config["initial_recon_zones"]
        for kind in fleet:
            def placement(h):
                same = sum(d["drone_class"] == kind and d["home_hub"] == h["id"] for d in draft)
                recon = min((dist(h, z) for z in zones), default=0) if kind == "SCOUT" else 0
                return 2 * same + counts[h["id"]] / (1 + 0.15 * h["charge_pads"]) + recon / 1500
            hub = min(hubs, key=placement)
            counts[hub["id"]] += 1
            draft.append({"drone_class": kind, "home_hub": hub["id"]})
        return draft or None

    def dock(self, x, y):
        for h in self.hubs:
            if hypot(h["x"] - x, h["y"] - y) <= DOCK:
                return h
        return None

    def return_leg(self, spec, x, y, t, battery, weight=0, preferred=None, drone=None):
        """Pick a landing, allowing unpowered docks as safe refuges."""
        best = None
        cost = 1e9
        for hub in sorted(self.hubs, key=lambda h: hypot(h["x"] - x, h["y"] - y)):
            hid = hub["id"]
            length = max(0, hypot(hub["x"] - x, hub["y"] - y) - DOCK)
            eta = length / spec["max_speed"]
            if hid != preferred and eta * 0.85 > cost + 4:
                continue
            # Even a perfect tailwind cannot improve on these lower bounds.
            steps = ceil(length / (spec["max_speed"] + self.air.max_drift))
            minimum = length * DIST_DRAIN_COEFF + steps * (spec["base_drain"] + WEIGHT_DRAIN_COEFF * weight)
            if minimum + 0.1 > battery or (hid != preferred and steps + minimum / 7 >= cost):
                continue
            previous = self.previous.get(drone["id"]) if drone and t == 0 else None
            leg = self.air.flight(spec, x, y, t, hub, DOCK, weight, previous=previous)
            if not leg or leg[1] + 0.1 > battery:
                continue
            end, energy, _, _, _ = leg
            wait = 0
            if hub["blackout_in"] is not None and hub["blackout_in"] <= end + 2:
                wait = max(0, hub["blackout_end"] - self.tick - end + 1)
            pads = max(1, hub["charge_pads"])
            queue = max(0, self.busy[hid] + hub["occupied_pads"] - pads) / pads
            penalty = min(12, wait) + 2 * queue
            if preferred == hid:
                # Keep a deliberate repositioning trip from turning back.
                penalty -= 32
            price = end - t + energy / 7 + penalty
            # Prefer a hub missing this class if there's time for another job.
            # Losing the reserve costs more than duplicating coverage.
            if drone is not None and self.air.left - end > 15:
                base = self.bases[drone["id"]]
                peers = self.coverage[hid, spec["max_payload"]] - int(base == hid)
                if peers > 0:
                    price += 16
            if battery - energy < LAUNCH_MARGIN:
                price += 20
            if price < cost:
                best = (leg, hid, penalty)
                cost = price
        return best

    def tour(self, d, route, pickup):
        """Simulate the entire loaded trip and reserve energy through landing."""
        spec = DRONE_SPECS[d["drone_class"]]
        t = int(pickup)
        x, y = d["x"], d["y"]
        weight = sum(o["weight"] for o in route)
        energy = value = 0
        command = None
        for order in route:
            limit = min(self.air.left - 1, order["expire_tick"] - self.tick, HORIZON - 1)
            previous = self.previous.get(d["id"]) if t == 0 else None
            leg = self.air.flight(spec, x, y, t, order, DROP, weight, limit, previous)
            if not leg or leg[0] > limit:
                return None
            t, drain, x, y, move = leg
            if inside(x, y, self.air.zones[t]):
                return None
            if command is None:
                command = move
            energy += drain
            if not self.dock(x, y):
                energy += 0.3 * (STORM_BATTERY_MULT if inside(x, y, self.air.storms[t]) else 1)
            value += reward(order, self.tick + t, self.tick)
            weight -= order["weight"]
            t += 1
        capacity = d["max_battery"] if pickup else d["battery"]
        if energy >= capacity:
            return None
        # Near the end, hovering until the last frame can be cheaper than landing.
        hover = (self.air.left - t) * HOVER_DRAIN * STORM_BATTERY_MULT
        home = self.return_leg(spec, x, y, t, capacity - energy, drone=d)
        if (self.air.left - t <= HOLD_LIMIT and (not home or hover < home[0][1])
                and not any(inside(x, y, zones) for zones in self.air.zones[t:self.air.left])):
            energy += hover
            end, hid, penalty = t, None, 0
        elif home:
            leg, hid, penalty = home
            energy += leg[1]
            end = leg[0]
        else:
            return None
        # Reserve extra energy on long tours beyond the reliable forecast.
        margin = LAUNCH_MARGIN + 0.5 * max(0, end - 13) if pickup else 0.2
        if energy + margin > capacity:
            return None
        charge = energy / CHARGE_RATE_PER_TICK
        duration = min(self.air.left, end + charge + penalty)
        # Keep some capacity free for future urgent arrivals. Once the
        # remaining time is short, use every feasible delivery opportunity.
        if pickup and self.air.left > ENDGAME and value < MIN_RATE * duration:
            return None
        rating = value / (duration + 3) ** 0.8
        return rating, energy + margin, command, hid

    def candidates(self, d, hub):
        """Shortlist useful single stops and compact sequences before simulation."""
        ready = []
        speed = d["max_speed"]
        capacity = d["max_payload"]
        for o in self.waiting[hub["id"]]:
            if o["id"] in self.claimed or o["weight"] > capacity:
                continue
            travel = max(0, dist(d, o) - DROP) / speed
            if travel + 1 > min(o["expire_tick"] - self.tick, self.air.left - 1) * 1.4:
                continue
            rank = reward(o, self.tick + 1 + ceil(travel), self.tick) / (travel + 2) ** 0.8
            ready.append((rank, travel, o))
        ready.sort(key=lambda p: -p[0])
        ready = ready[:10]
        for _, _, o in ready[:6]:
            yield [o]

        pairs = []
        for _, travel, a in ready:
            ta = self.tick + 1 + ceil(travel)
            va = reward(a, ta, self.tick)
            for _, direct, b in ready:
                if a is b or a["weight"] + b["weight"] > capacity:
                    continue
                leg = dist(a, b) / speed
                if leg > direct + 2:
                    continue
                tb = ta + 1 + ceil(leg)
                if tb > b["expire_tick"] + 2 or tb >= self.tick + self.air.left + 2:
                    continue
                vb = reward(b, tb, self.tick)
                pairs.append(((va + vb) / (travel + leg + direct + 4), a, b))
        pairs.sort(key=lambda p: -p[0])
        for _, a, b in pairs[:6]:
            yield [a, b]

    def promising(self, d, route):
        """Optimistic bound before simulating. Ignore storms and assume tailwinds."""
        spec = DRONE_SPECS[d["drone_class"]]
        speed = spec["max_speed"] + self.air.max_drift
        weight = sum(o["weight"] for o in route)
        here = d
        clearance = DROP
        t = 1
        energy = value = 0
        for o in route:
            distance = max(0, dist(here, o) - clearance)
            steps = ceil(distance / speed)
            t += steps
            if t >= self.air.left or self.tick + t > o["expire_tick"]:
                return False
            value += reward(o, self.tick + t, self.tick)
            energy += distance * DIST_DRAIN_COEFF + steps * (spec["base_drain"] + weight * WEIGHT_DRAIN_COEFF)
            weight -= o["weight"]
            t += 1
            here, clearance = o, 2 * DROP
        if energy + LAUNCH_MARGIN > d["max_battery"]:
            return False
        return self.air.left <= ENDGAME or value >= MIN_RATE * min(self.air.left, t + energy / CHARGE_RATE_PER_TICK)

    def local(self, d, hub):
        best = 0
        choice = None
        for route in self.candidates(d, hub):
            if not self.promising(d, route):
                continue
            plan = self.tour(d, route, True)
            if not plan:
                continue
            rating, needed, _, hid = plan
            if needed > d["battery"]:
                if hub["power_status"] == "OUTAGE":
                    continue
                rating *= 0.96 ** ceil((needed - d["battery"]) / CHARGE_RATE_PER_TICK)
            if rating > best:
                choice = (route, needed, hid)
                best = rating
        return choice

    def move(self, d, cmd, label):
        x, y, drain, turn = cmd
        if d["battery"] < drain + 0.02:
            return {"type": "IDLE", "debug_label": "low battery"}
        if turn:
            self.turns[d["id"]] = turn
        return {"type": "MOVE", "x": x, "y": y, "debug_label": label}

    def escape(self, d, spec):
        """A drifting obstacle can invalidate both nominal tangents in flight.
        Search a fan of first steps and re-simulate the landing from each one.
        """
        x, y = d["x"], d["y"]
        weight = d["payload_weight"]
        speed = spec["max_speed"]
        if inside(x, y, self.air.storms[0]):
            speed *= STORM_SPEED_MULT
        wx, wy = self.air.wind[0]
        best = None
        cost = 1e9
        for i in range(32):
            angle = i * (2 * pi / 32)
            mx = min(self.air.size, max(0, x + speed * cos(angle)))
            my = min(self.air.size, max(0, y + speed * sin(angle)))
            nx = min(self.air.size, max(0, mx + wx))
            ny = min(self.air.size, max(0, my + wy))
            if collision(x, y, nx, ny, self.air.active) or inside(nx, ny, self.air.zones[1]):
                continue
            energy = spec["base_drain"] + DIST_DRAIN_COEFF * hypot(nx - x, ny - y)
            energy += WEIGHT_DRAIN_COEFF * weight
            if collision(x, y, nx, ny, self.air.storms[0]):
                energy *= STORM_BATTERY_MULT
            left = d["battery"] - energy
            if left < 0.1:
                continue
            home = self.return_leg(spec, nx, ny, 1, left, weight)
            if home:
                score = energy + home[0][1]
            else:
                distance = min(hypot(h["x"] - nx, h["y"] - ny) for h in self.hubs)
                score = 1000 + energy + distance * (DIST_DRAIN_COEFF + spec["base_drain"] / speed)
            if score < cost:
                best = (mx, my, energy, None)
                cost = score
        if best:
            return self.move(d, best, "escape")
        return {"type": "IDLE", "debug_label": "wait for gap"}

    def land(self, d, preferred=None):
        spec = DRONE_SPECS[d["drone_class"]]
        home = self.return_leg(spec, d["x"], d["y"], 0, d["battery"], d["payload_weight"],
                               preferred, d)
        can_hold = (self.air.left <= HOLD_LIMIT
                    and self.air.left * HOVER_DRAIN * STORM_BATTERY_MULT + 0.01 < d["battery"]
                    and not any(inside(d["x"], d["y"], z) for z in self.air.zones[:self.air.left]))
        if can_hold and not d["cargo"] and (not home or home[0][0] >= self.air.left):
            return {"type": "IDLE", "debug_label": "hold"}
        if home:
            leg, hid, _ = home
            if leg[4]:
                self.busy[hid] += 1
                return self.move(d, leg[4], "dock " + hid)
        if can_hold:
            return {"type": "IDLE", "debug_label": "hold"}
        return self.escape(d, spec)

    def carry(self, d, hub):
        cargo = [self.orders[oid] for oid in d["cargo"]]
        target = cargo[0]
        if dist(d, target) <= DROP:
            drain = 0 if hub else 0.3 * (STORM_BATTERY_MULT if inside(
                d["x"], d["y"], self.air.storms[0]) else 1)
            if d["battery"] > drain + 0.02 and not inside(d["x"], d["y"], self.air.zones[0]):
                return {"type": "DELIVER", "order_id": target["id"], "debug_label": "deliver"}
        plan = self.tour(d, cargo, False)
        if plan and plan[2]:
            return self.move(d, plan[2], "drop " + target["id"])
        if hub:
            return {"type": "UNLOAD", "hub_id": hub["id"], "order_ids": d["cargo"], "debug_label": "recover"}
        return self.land(d)

    def reposition(self, d, here):
        """Redistribute surplus aircraft according to observed order arrivals."""
        if self.air.left < 9 or d["battery"] < 0.85 * d["max_battery"]:
            return None
        spec = DRONE_SPECS[d["drone_class"]]
        # Avoid moving a Scout to a hub that already has as many Scouts,
        # and apply the same rule to Runners and Heavies.
        cap = d["max_payload"]
        if self.supply[here["id"]] < self.share[here["id"]] + 1.0:
            return None
        best = 0
        choice = None
        for hub in self.hubs:
            hid = hub["id"]
            if hub is here or self.supply[hid] > self.share[hid] - 1:
                continue
            if self.coverage[hid, cap] >= self.coverage[here["id"], cap]:
                continue
            travel = dist(d, hub) / d["max_speed"]
            if travel + 7 > self.air.left:
                continue
            leg = self.air.flight(spec, d["x"], d["y"], 0, hub, DOCK, 0)
            if not leg or not leg[4] or leg[1] + 10 > d["battery"]:
                continue
            if hub["blackout_in"] is not None and hub["blackout_in"] <= leg[0]:
                if hub["blackout_end"] > self.tick + leg[0] + 6:
                    continue
            score = (self.share[hid] - self.supply[hid]) / (leg[0] + 10)
            if score > best:
                best = score
                choice = hid, leg[4]
        if choice:
            hid, cmd = choice
            self.destinations[d["id"]] = hid
            self.busy[hid] += 1
            self.supply[here["id"]] -= 1
            self.supply[hid] += 1
            self.bases[d["id"]] = hid
            self.coverage[here["id"], cap] -= 1
            self.coverage[hid, cap] += 1
            return self.move(d, cmd, "seek " + hid)
        return None

    def recon(self, free, state, actions):
        """One volunteer per zone. A sensor only needs to graze its center."""
        for zone in state["recon_zones"]:
            # Give passing aircraft a chance to scan first, except in short windows.
            dispatch = min(zone["active_tick"] + 12, zone["expire_tick"] - 16)
            if not zone["hidden_order_count"] or self.air.left < 12 or self.tick < dispatch:
                continue
            if any(not d["crashed"] and dist(d, zone) < d["sensor_radius"] - 0.01
                   for d in state["drones"]):
                continue
            zid = zone["id"]

            def cost(item):
                d, hub = item
                ticks = (dist(d, zone) - d["sensor_radius"]) / d["max_speed"]
                return ticks - 6 * (self.scans.get(zid) == d["id"]) + 2 * bool(hub)

            for d, hub in sorted(free, key=cost):
                did = d["id"]
                if did in actions or d["battery"] < 10:
                    continue
                spec = DRONE_SPECS[d["drone_class"]]
                limit = min(zone["expire_tick"] - self.tick + 1, self.air.left - 10)
                leg = self.air.flight(spec, d["x"], d["y"], 0, zone, d["sensor_radius"] - 0.03, 0, limit)
                if not leg or not leg[4]:
                    continue
                end, energy, x, y, cmd = leg
                if self.return_leg(spec, x, y, end, d["battery"] - energy - 6):
                    self.scans[zid] = did
                    self.destinations.pop(did, None)
                    actions[did] = self.move(d, cmd, "scan " + zid)
                    break

    def decide(self, state):
        self.tick = state["tick"]
        self.previous, self.turns = self.turns, {}
        self.air = Airspace(state, self.warnings)
        self.hubs = state["hubs"]
        self.busy = {h["id"]: 0 for h in self.hubs}
        # Estimate class coverage from the last projected landing hub.
        # Repositioning updates these counts as aircraft commit this tick.
        self.coverage = Counter((self.bases[d["id"]], d["max_payload"])
                                for d in state["drones"] if not d["crashed"])
        self.claimed = set()
        self.waiting = {h["id"]: [] for h in self.hubs}
        self.orders = {o["id"]: o for o in state["orders"]}
        for o in state["orders"]:
            if o["id"] not in self.seen:
                self.demand[o["origin_hub_id"]] += 1
                self.seen.add(o["id"])
            if o["status"] == "AVAILABLE":
                self.waiting[o["hub_id"]].append(o)
        actions = {}
        free = []
        for d in state["drones"]:
            if d["crashed"]:
                continue
            hub = self.dock(d["x"], d["y"])
            if d["cargo"]:
                actions[d["id"]] = self.carry(d, hub)
            else:
                free.append((d, hub))
        for d, hub in free:
            if hub:
                self.bases[d["id"]] = hub["id"]
        self.supply = Counter(self.bases.values())
        # Eight pseudo-orders per hub keep small early bursts from moving the fleet.
        self.share = {h["id"]: len(self.bases) * (8 + self.demand[h["id"]])
                      / (8 * len(self.hubs) + len(self.seen)) for h in self.hubs}
        self.recon(free, state, actions)
        # Assign the least versatile aircraft first, preserving scarce capacity.
        for d, hub in sorted(free, key=lambda p: (p[0]["max_payload"], -p[0]["battery"])):
            did = d["id"]
            if did in actions:
                continue
            if hub:
                self.destinations.pop(did, None)
                choice = self.local(d, hub)
                if choice and d["battery"] >= choice[1]:
                    route, _, hid = choice
                    ids = [o["id"] for o in route]
                    self.claimed.update(ids)
                    if hid:
                        self.bases[did] = hid
                    actions[did] = {"type": "LOAD", "hub_id": hub["id"], "order_ids": ids,
                                    "debug_label": ("pair " if len(ids) > 1 else "load ") + route[0]["priority"]}
                elif not choice and (seek := self.reposition(d, hub)):
                    actions[did] = seek
                elif hub["power_status"] != "OUTAGE" and d["battery"] < d["max_battery"]:
                    actions[did] = {"type": "CHARGE", "hub_id": hub["id"], "debug_label": "recharge"}
                else:
                    actions[did] = {"type": "IDLE", "debug_label": "standby"}
            else:
                actions[did] = self.land(d, self.destinations.get(did))
        return [dict(action, drone_id=did) for did, action in actions.items()]
