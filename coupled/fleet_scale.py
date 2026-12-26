"""
fleet_scale.py -- how many vehicles, and how many of them are AVs?

100, 100 (a repeat with other random days), 1,000 and 10,000 vehicles in total, each with 2, 4, 6, 8 and 10 % AVs [USER],
on ordinary weekdays with the existing 4 depots. 0 % AVs is the reference for the traffic metric.

  * Human vehicles make 4 trips a day, so 1,000 vehicles is the traffic the road capacities were calibrated to.
    An AV serves 11.3 rides a day, as in the main model.
  * Roads: "fixed" keeps the main model's capacities, so more vehicles means more congestion. "scaled" multiplies them
    by vehicles / 1,000, i.e. the same city drawn with more or fewer vehicles.
  * AVs replace human vehicles: the trips of the replaced vehicles are dropped and all other human trips stay the same,
    so every AV share is compared with 0 % on identical trips (traffic_metric.matched_hours).

What has to change with fleet size
  * Chargers: one per 14 AVs (config.AVS_PER_PORT), at least the main model's 2 per depot.
  * Depot power: each depot has a service sized for its chargers and is dark when its node's bus is dark. (The 33-bus
    feeder can host at most 2.2 MW at one bus; 4 depots for 1,000 AVs need 7.8 MW.)
  * Pickup inside a zone. A 10-node network puts an idle AV "at" the rider with 0 minutes of driving as soon as the
    fleet is large. The drive inside the zone is added with the square-root law: mean distance to the nearest of n idle
    AVs in area A = 0.5 sqrt(A / n) [SRC: Larson & Odoni 1981], x 1.3 circuity, at 25 mph.
  * AV-caused incidents (rows 4-6) scale with the AVs' share of miles, row 8 with the number of AVs.
  * Several stalled AVs on one road are bottlenecks in series, so the worst one sets the capacity.

With the main model's demand and 2 ports, no zone pickup and the product rule, ScaledSim gives exactly CoupledSim's
results (check).

    python -m coupled.fleet_scale check      # ScaledSim == CoupledSim
    python -m coupled.fleet_scale run
    python -m coupled.fleet_scale report
"""
import csv
import math
import os
import random
import sys
import time
from collections import defaultdict
from heapq import heappop, heappush
from itertools import count
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import config as C
from . import feeder_sensitivity as FS
from .sim import CoupledSim, GridLink, _poisson
from av_traffic_sim_tod import EDGE_HAZARDS, EDGES, NODES, Sim, ekey

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
OUT = os.path.join(RES, "fleet_scale_runs.csv")
_W = {}
_H0 = {k: v["H"] for k, v in EDGE_HAZARDS.items()}
_M0 = {k: v["H"] for k, v in C.MULTI_EDGE_ROWS.items()}
BASE = tuple(C.EXISTING_DEPOTS)


class ScaledSim(CoupledSim):
    """n_av AVs of one company. demand: None = the main model's; else (human vehicles' trips, AV requests a day) from
    make_demand(). power: "dedicated" (own service per depot) or "shared" (depots sit on the 33-bus feeder)."""

    def __init__(self, seed, n_av, built, events, feeder, profiles, ports, demand=None, road_scale=1.0,
                 power="dedicated", signals=True, zone_pickup=True, series_stalls=True, company="Waymo"):
        f = dict(name=company, n_av=n_av, requests_per_day=C.WAYMO["requests_per_day"])
        super().__init__(seed, [f], {company: built}, set(built), events, feeder, signals=signals, profiles=profiles)
        self.p.capacity_vph = {k: v * road_scale for k, v in self.p.capacity_vph.items()}
        self.ports, self.rated = ports, ports * C.PORT_MW
        self.power, self.zone_pickup, self.series = power, zone_pickup, series_stalls
        self.trip_ids = None
        if demand is not None:
            self.human_demand, self.trip_ids, self.av_demand = demand
        if power == "shared":
            self.grid.demand = {f"N{n}": (self.rated if n in built else 0.0) for n in C.NODE_BUS}
        self.by_vid = {a.vid: a for a in self.avs}
        self.flow = defaultdict(int)
        self.E = {}
        for u, v, _ in EDGES:
            e = self.g.edges[u, v]
            for a, b in ((u, v), (v, u)):
                self.E[(a, b)] = (ekey(u, v), e["miles"], e["ff"], self.p.capacity_vph[e["cls"]])
        self._cf, self._cf_t, self._pm = {}, -1, {}
        self.kwh, self.port_min, self.peak_kw = 0.0, 0, 0.0
        self.zone_min = []                     # minutes of every pickup spent inside the zone

    # ---------------------------------------------------------------- roads
    def cap_factor(self, u, v):
        if self._cf_t != self.t:
            self._cf, self._cf_t = {}, self.t
        k = (u, v)
        if k not in self._cf:
            self._cf[k] = self._cap(u, v)
        return self._cf[k]

    def _cap(self, u, v):
        if not self.series:
            return CoupledSim.cap_factor(self, u, v)
        ev = self.cap_events[(u, v)]
        st = [x for x in ev if x[2] in ("7", "7b")]
        if len(st) < 2:
            return CoupledSim.cap_factor(self, u, v)
        self.cap_events[(u, v)] = [x for x in ev if x[2] not in ("7", "7b")] + [min(st, key=lambda x: x[1])]
        f = CoupledSim.cap_factor(self, u, v)
        self.cap_events[(u, v)] = ev
        return f

    def travel_time(self, u, v):
        _, _, ff, cap = self.E[(u, v)]
        tti = 1 + self.p.bpr_alpha * (self.flow[(u, v)] / (cap * self.cap_factor(u, v))) ** self.p.bpr_beta
        return ff * min(tti, self.p.max_tti)

    def routes(self):
        if self._route_t == self.t:
            return self._dist, self._paths
        adj = {n: [] for n in NODES}
        for u, v, _ in EDGES:
            if ekey(u, v) not in self.blocked:
                adj[u].append((v, self.travel_time(u, v)))
                adj[v].append((u, self.travel_time(v, u)))
        self._dist, self._paths = {}, {}
        for s in NODES:                        # networkx's Dijkstra, same tie-breaking, without the graph overhead
            dist, seen, paths, c = {}, {s: 0}, {s: [s]}, count()
            fringe = [(0, next(c), s)]
            while fringe:
                d, _, v = heappop(fringe)
                if v in dist:
                    continue
                dist[v] = d
                for u, w in adj[v]:
                    if u not in dist and (u not in seen or d + w < seen[u]):
                        seen[u] = d + w
                        heappush(fringe, (d + w, next(c), u))
                        paths[u] = paths[v] + [u]
            self._dist[s], self._paths[s] = dist, paths
        self._route_t = self.t
        return self._dist, self._paths

    def path_miles(self, path):
        k = tuple(path)
        if k not in self._pm:
            self._pm[k] = sum(self.E[(a, b)][1] for a, b in zip(path, path[1:]))
        return self._pm[k]

    def take_next_edge(self, veh):
        _, paths = self.routes()
        route = paths[veh.node].get(veh.dest)
        if route is None:
            veh.state = "waiting"
            return
        exp = veh.planned[veh.planned.index(veh.node):] if veh.node in veh.planned else None
        if route != exp:
            veh.reroutes += 1
            veh.planned = route
        de = (veh.node, route[1])
        tt = self.travel_time(*de)
        veh.edge_q, veh.edge_cf = self.flow[de], self.cap_factor(*de)
        self.entries[de].append(self.t)
        self.flow[de] += 1
        hr = self.hourly[self.t // 60 % 24]
        hr["tti_sum"] += tt / self.E[de][2]
        hr["tti_n"] += 1
        veh.edge, veh.edge_left, veh.edge_total, veh.state = de, tt, tt, "driving"

    def _strand_on_edge(self, veh, miles_done):
        super()._strand_on_edge(veh, miles_done)
        self._cf_t = -1

    def advance(self, veh):
        t = self.t
        if veh.is_av and veh.stall_until > t:
            veh.stuck_min += 1
            return
        key, miles, _, cap = self.E[veh.edge]
        if key in self.blocked:
            veh.stuck_min += 1
            return
        cf = self.cap_factor(*veh.edge)
        old = veh.edge_cf
        if cf > 0 and old > 0 and abs(cf - old) > 1e-9:
            r = self._tti(*veh.edge, veh.edge_q, cf) / self._tti(*veh.edge, veh.edge_q, old)
            veh.edge_left *= r
            veh.edge_total *= r
            veh.edge_cf = cf
        if veh.is_av and veh.range_mi <= miles:
            left = veh.edge_left - 1
            done = miles if left <= 0.5 else miles * (1 - left / veh.edge_total)
            if veh.range_mi - done <= 0:
                self._strand_on_edge(veh, max(veh.range_mi, 0.0))
                return
        veh.edge_left -= 1
        if veh.edge_left > 0.5:
            return
        if veh.is_av:
            veh.range_mi -= miles
            self.vmt["av_pax" if veh.leg == "in_service" else "av_empty"] += miles
        else:
            self.vmt["human"] += miles
        veh.node, veh.edge = veh.edge[1], None
        if veh.node == veh.dest:
            self.leg_done(veh)
        else:
            self.take_next_edge(veh)

    # ---------------------------------------------------------------- depots
    def update_hazards(self):
        g, power = self.grid, self.power
        if power != "shared":
            dark, _ = GridLink.state(g, self.t)
            mw = {n: (0.0 if power == "dedicated" and n in dark else self.rated) for n in C.NODE_BUS}
            g.state = lambda t, r=(dark, mw): r
        super().update_hazards()

    def depot_rate(self, n):
        k = max(len(self.charging_at[n]), 1)
        return self.p.charge_kwh_per_min * self.p.mi_per_kwh * min(1.0, self.depot_mw.get(n, 0.0) / (k * C.PORT_MW))

    def nearest_charger(self, node, co=None):
        dist = self.routes()[0][node]
        best = None
        for c in self.working_chargers():
            if (co is not None and c not in self.access[co]) or c not in dist:
                continue
            busy = len(self.charging_at[c]) + len(self.charge_queue[c])
            wait = max(0, busy - self.ports + 1) * C.SESSION_MIN / self.ports
            slow = C.SESSION_MIN * (1.0 / max(self.depot_mw[c] / self.rated, 0.05) - 1.0)
            s = dist[c] + wait + slow
            if best is None or s < best[0]:
                best = (s, c)
        return best[1] if best else None

    def try_charge(self, av):
        n = av.node
        if n in self.dark or n not in self.p.chargers or n not in self.access[av.co]:
            self.send_to_charger(av)
            return
        if len(self.charging_at[n]) >= self.ports:
            av.state, av.q_since = "charge_queue", self.t
            self.charge_queue[n].append(av.vid)
            return
        if av.q_since is not None:
            self.queue_wait_min += self.t - av.q_since
            av.q_since = None
        av.state = "charging"
        self.charging_at[n].add(av.vid)
        self.charge_log.append(n)

    def step_charging(self, av):
        n = av.node
        new = min(self.p.av_max_range_mi, av.range_mi + self.depot_rate(n))
        self.kwh += (new - av.range_mi) / self.p.mi_per_kwh
        av.range_mi = new
        if new >= self.p.av_max_range_mi - 1e-6:
            self.charging_at[n].discard(av.vid)
            av.state, av.leg = "idle", None
            if self.charge_queue[n]:
                self.try_charge(self.by_vid[self.charge_queue[n].popleft()])

    # ---------------------------------------------------------------- riders
    def _zone_drive(self, n_idle):
        """(miles, minutes) to the nearest of n_idle AVs inside the rider's zone: square-root law."""
        d = 1.3 * 0.5 * math.sqrt(C.ZONE_SQ_MI / max(n_idle, 1))
        return d, d / self.p.ff_speed_mph["art"] * 60

    def leg_done(self, veh):
        if veh.is_av and veh.leg == "to_pickup" and self.zone_pickup and veh.zone is not None:
            mi, mn = veh.zone
            veh.zone = None
            veh.range_mi -= mi
            self.vmt["av_empty"] += mi
            self.zone_min.append(mn)
            veh.state, veh.access_until = "access", self.t + round(mn)
            if veh.access_until > self.t:
                return
        super().leg_done(veh)

    def dispatch(self):
        dist, paths = self.routes()
        idle = defaultdict(list)
        for av in self.avs:
            if av.state == "idle":
                idle[av.node].append(av)
        after, still = {}, []
        for r in self.pending:
            if self.t - r["request_min"] > self.p.av_max_wait_min:
                self._log_request(r, served=False, reason="no vehicle within max wait")
                continue
            co, o, d = r["co"], r["origin"], r["dest"]
            if self.paused[co] > self.t or d not in dist[o]:
                still.append(r)
                continue
            if d not in after:
                c = self.nearest_charger(d, co)
                after[d] = (self.path_miles(paths[d][c]) + self.p.av_reserve_mi) if c is not None \
                    else self.p.av_charge_threshold_mi
            trip = self.path_miles(paths[o][d]) + after[d]
            best = None
            for n, lst in idle.items():
                if not lst or o not in dist[n] or (best is not None and dist[n][o] > best[0]):
                    continue
                need = self.path_miles(paths[n][o]) + trip
                for av in lst:                      # vehicle-number order, so the first that qualifies is the tie-break
                    if av.range_mi >= need:
                        cand = (dist[n][o], av.vid, av)
                        if best is None or cand[:2] < best[:2]:
                            best = cand
                        break
            if best is None:
                still.append(r)
                continue
            av = best[2]
            r["assign_min"], r["av"] = self.t, av.vid
            av.req = r
            if self.zone_pickup:                    # an AV from another zone starts from the zone's centre: n = 1
                av.zone = self._zone_drive(len(idle[o]) if av.node == o else 1)
            idle[av.node].remove(av)
            self.start_leg(av, o, "to_pickup")
        self.pending = still

    # ---------------------------------------------------------------- main loop
    def step(self):
        t, kwh0 = self.t, self.kwh
        for de, q in self.entries.items():
            while q and q[0] <= t - 60:
                q.popleft()
            self.flow[de] = len(q)
        self.update_hazards()
        self._cf_t = -1
        for veh in self.humans + self.avs:
            s = veh.state
            if veh.is_av and veh.retire_at is not None and t >= veh.retire_at and s != "towed":
                if veh.req:
                    self._log_request(veh.req, served=False, reason="vehicle retrieved (row 7)")
                    veh.req = None
                veh.state, veh.edge = "towed", None
            elif s == "driving":
                self.advance(veh)
            elif s == "waiting":
                veh.wait_min += 1
                self.take_next_edge(veh)
            elif s == "charging":
                self.step_charging(veh)
            elif s == "access":
                if t >= veh.access_until:
                    self.leg_done(veh)
            elif s == "idle" and veh.is_av and veh.range_mi < self.p.av_charge_threshold_mi:
                self.send_to_charger(veh)
        self.humans = [h for h in self.humans if h.state != "done"]
        for i, (o, d) in enumerate(self.human_demand.get(t, [])):
            veh = self._new_human(o)
            if self.trip_ids is not None:
                veh.vid = self.trip_ids[t][i]
            self.start_leg(veh, d, "trip")
        for o, d, co in self.av_demand.get(t, []):
            self.pending.append(dict(request_min=t, origin=o, dest=d, co=co))
        self.dispatch()
        self.port_min += sum(len(x) for x in self.charging_at.values())
        self.peak_kw = max(self.peak_kw, (self.kwh - kwh0) * 60)
        self.sig_node_min += len(self.sig_dark)
        self.depot_dark_min += sum(self.depot_mw[n] <= 1e-9 for n in self.p.chargers)
        self.t += 1

    def metrics(self):
        m = super().metrics()
        av, n = self.vmt["av_pax"] + self.vmt["av_empty"], max(len(self.avs), 1)
        m.update(av_vmt_share_pct=100 * av / max(av + self.vmt["human"], 1e-9), mi_per_av=av / n, kwh_per_av=self.kwh / n,
                 depot_mwh=self.kwh / 1000, peak_mw=self.peak_kw / 1000,
                 port_use_pct=100 * self.port_min / (1440 * self.ports * len(self.p.chargers)),
                 queue_min_per_av=self.queue_wait_min / n, unfinished_trips=len(self.humans),
                 zone_pickup_min=float(np.mean(self.zone_min)) if self.zone_min else 0.0)
        return m


# ============================================================ the runs
RUNS = [("100 (a)", 100, 0), ("100 (b)", 100, 1000), ("1,000", 1000, 0), ("10,000", 10000, 0)]   # label, vehicles, first seed
SHARES = (0.0,) + C.AV_SHARES
DAYS = {100: 20, 1000: 20, 10000: 10}
COLS = ("all_requests", "all_served", "all_rider_wait", "all_unserved_pct", "zone_pickup_min", "human_trips",
        "unfinished_trips", "human_delay_per_trip", "mean_tti", "peak_tti", "av_vmt_share_pct", "mi_per_av", "kwh_per_av",
        "depot_mwh", "peak_mw", "port_use_pct", "queue_min_per_av", "stranded")


def make_demand(seed, vehicles, share, profiles):
    """Human trips of `vehicles` vehicles minus the replaced ones, and the AVs' ride requests."""
    pick = lambda rng: tuple(rng.sample(range(1, 11), 2))
    rng, human, ids, k = random.Random(seed * 7919 + 201), defaultdict(list), defaultdict(list), 0
    for h in range(24):
        for _ in range(_poisson(rng, C.TRIPS_PER_HUMAN_VEHICLE * vehicles * profiles["human_trips_weekday"][h])):
            t, od, u = h * 60 + rng.randrange(60), pick(rng), rng.random()
            if u >= share:                       # u = which vehicle: the same trips drop out for every seed and road case
                human[t].append(od)
                ids[t].append(k)
            k += 1
    rng, av, n_av = random.Random(seed * 7919 + 202), defaultdict(list), round(vehicles * share)
    for h in range(24):
        for _ in range(_poisson(rng, C.REQUESTS_PER_AV_DAY * n_av * profiles["av_trips_weekday"][h])):
            t = h * 60 + rng.randrange(60)
            av[t].append((*pick(rng), "Waymo"))
    return human, ids, av


def ports_for(n_av):
    return max(C.PORTS_PER_DEPOT, round(n_av / C.AVS_PER_PORT / len(BASE)))


def _init():
    FS._init()
    _W["feeder"] = FS._feeder("deck", FS.targeted()["hwd_nowui"])


def _day(vehicles, share, seed, roads):
    from .scenarios import ordinary
    n_av = round(vehicles * share)
    av_mi, hu_mi = 175.0 * n_av, 12.78 * C.TRIPS_PER_HUMAN_VEHICLE * vehicles * (1 - share)   # 175 mi per AV-day (pilot)
    s = av_mi / (av_mi + hu_mi)
    for r in ("1", "2"):
        EDGE_HAZARDS[r]["H"] = _H0[r] * (1 - s) / 0.95
    for r in ("4", "5"):
        EDGE_HAZARDS[r]["H"] = _H0[r] * s / 0.05
    C.MULTI_EDGE_ROWS["3"]["H"], C.MULTI_EDGE_ROWS["6"]["H"] = _M0["3"] * (1 - s) / 0.95, _M0["6"] * s / 0.05
    C.AMP_P_GIVEN_PRESENT = C.AMP_PER_AV_YEAR * n_av / (365 * 147)    # ~147 incidents a day start with an AV on the road
    prof = FS._W["prof"]
    return ScaledSim(seed, n_av, BASE, ordinary(None), _W["feeder"], prof, ports_for(n_av),
                     demand=make_demand(seed, vehicles, share, prof),
                     road_scale=vehicles / 1000 if roads == "scaled" else 1.0).run()


def run_job(job):
    from .traffic_metric import matched_hours
    label, vehicles, seed, roads = job
    rows, base = [], None
    for share in SHARES:
        sim = _day(vehicles, share, seed, roads)
        base = base or sim.human_trip_delay
        e, b, k, lost = matched_hours(sim.human_trip_delay, base)
        m, n_av = sim.metrics(), round(vehicles * share)
        rows.append(dict(run=label, vehicles=vehicles, av_pct=round(100 * share), avs=n_av, roads=roads, seed=seed,
                         chargers=ports_for(n_av) * len(BASE), extra_min=round(float(e.sum()), 1),
                         base_min=round(float(b.sum()), 1), trips_matched=k,
                         **{c: round(float(m[c]), 4) for c in COLS}))
    return rows


def run(procs=2):
    js = [(lab, v, s0 + i, roads) for roads in ("fixed", "scaled") for lab, v, s0 in RUNS for i in range(DAYS[v])]
    t0 = time.time()
    rows = []
    with Pool(procs, initializer=_init) as pool:
        for i, r in enumerate(pool.imap_unordered(run_job, js, chunksize=1)):
            rows += r
            if (i + 1) % 10 == 0:
                print(f"  {i + 1}/{len(js)}, {time.time() - t0:.0f} s", flush=True)
    rows.sort(key=lambda r: (r["roads"], r["run"], r["av_pct"], r["seed"]))
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} days in {time.time() - t0:.0f} s", flush=True)


def report():
    """results/fleet_scale_summary.csv: mean over days of every run. Traffic = % change in delay from 0 % AVs, on the
    human trips that finish in both cases (summed over days); 95 % CI by bootstrap over days."""
    d = pd.read_csv(OUT)
    rng, rows = np.random.default_rng(2026), []
    for (roads, veh, lab, pct), g in d.groupby(["roads", "vehicles", "run", "av_pct"]):
        g = g.sort_values("seed")
        e, b = g.extra_min.to_numpy(), g.base_min.to_numpy()
        i = rng.integers(len(g), size=(2000, len(g)))
        bs = 100 * e[i].sum(1) / np.maximum(b[i].sum(1), 1e-9)
        rw = g.all_rider_wait.to_numpy()
        rows.append(dict(roads=roads, run=lab, vehicles=veh, av_pct=pct, avs=int(g.avs.iloc[0]), days=len(g),
                         chargers=int(g.chargers.iloc[0]), av_miles_pct=g.av_vmt_share_pct.mean(),
                         human_delay_min=g.human_delay_per_trip.mean(), mean_tti=g.mean_tti.mean(),
                         traffic_pct=100 * e.sum() / max(b.sum(), 1e-9), traffic_lo=np.percentile(bs, 2.5),
                         traffic_hi=np.percentile(bs, 97.5), rider_wait_min=rw.mean() if pct else np.nan,
                         rider_wait_se=rw.std(ddof=1) / np.sqrt(len(g)) if pct else np.nan,
                         unserved_pct=100 * (1 - g.all_served.sum() / max(g.all_requests.sum(), 1)) if pct else np.nan,
                         mi_per_av=g.mi_per_av.mean(), depot_mwh=g.depot_mwh.mean(), peak_mw=g.peak_mw.mean(),
                         charger_use_pct=g.port_use_pct.mean(), charge_queue_min_per_av=g.queue_min_per_av.mean()))
    t = pd.DataFrame(rows)
    t.round(3).to_csv(os.path.join(RES, "fleet_scale_summary.csv"), index=False)
    figure(t, os.path.join(FIG, "fig20_vehicle_count.png"))
    return t


def figure(t, path):
    from .report import plt, _hgrid, _note, BLUE, ORANGE, AQUA, MUTED, INK, INK2
    plt.rcParams.update({"font.size": 13})
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.6), gridspec_kw=dict(wspace=0.32))
    style = {"100 (a)": (MUTED, "o", "-"), "100 (b)": (MUTED, "s", "--"), "1,000": (BLUE, "D", "-"),
             "10,000": (ORANGE, "^", "-")}
    d = t[t.roads == "fixed"]
    for lab, (c, mk, ls) in style.items():
        g = d[d.run == lab].sort_values("av_pct")
        kw = dict(color=c, marker=mk, ls=ls, lw=2, ms=7, label=f"{lab} vehicles")
        axes[0].plot(g.av_pct, g.human_delay_min, **kw)
        r = g[g.av_pct > 0]
        axes[2].errorbar(r.av_pct, r.rider_wait_min, yerr=1.96 * r.rider_wait_se, capsize=3, **kw)
    axes[0].set_yscale("symlog", linthresh=1)
    axes[0].set_ylim(0, 200)
    axes[0].set_yticks([0, 1, 5, 10, 50, 100], ["0", "1", "5", "10", "50", "100"])
    axes[0].set_ylabel("human-driver delay (min per trip)")
    axes[0].set_title("Traffic delay", fontsize=14)
    for roads, c, mk, lab in (("fixed", BLUE, "D", "1,000 vehicles"), ("scaled", AQUA, "v", "10,000 vehicles, roads scaled x10")):
        g = t[(t.roads == roads) & (t.vehicles == (1000 if roads == "fixed" else 10000))].sort_values("av_pct")
        axes[1].errorbar(g.av_pct, g.traffic_pct, yerr=[g.traffic_pct - g.traffic_lo, g.traffic_hi - g.traffic_pct],
                         color=c, marker=mk, lw=2, ms=7, capsize=3, label=lab)
    axes[1].axhline(0, color=INK2, lw=1)
    axes[1].set_ylabel("change in delay from 0% AVs (%)")
    axes[1].set_title("What the AVs add to traffic", fontsize=14)
    axes[2].set_ylabel("rider wait (min per request)")
    axes[2].set_ylim(0, None)
    axes[2].set_title("Rider wait", fontsize=14)
    for ax in axes:
        ax.set_xlabel("AVs, % of all vehicles")
        ax.set_xticks([0, 2, 4, 6, 8, 10])
        ax.set_xlim(-0.4, 10.4)
        _hgrid(ax)
    axes[1].legend(frameon=False, fontsize=11, loc="upper left")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4, frameon=False, fontsize=12,
               bbox_to_anchor=(0.5, -0.07))
    fig.suptitle("How many vehicles, and how many of them AVs?", x=0.07, ha="left", fontsize=17, fontweight="bold", y=1.02)
    _note(fig, "Ordinary weekdays, existing 4 depots, one charger per 14 AVs (at least 2 per depot). Same roads in every run "
          "unless marked. Left axis is logarithmic above 1 min.\nMeans over 20 days (10 days for 10,000 vehicles); "
          "whiskers: 95% CI.", y=-0.17)
    fig.texts[-1].set_fontsize(11)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    plt.rcParams.update({"font.size": 10})


def check():
    """ScaledSim with the main model's demand and rules must equal CoupledSim, metric by metric and trip by trip."""
    from .scenarios import ordinary
    _init()
    prof, bad = FS._W["prof"], 0
    for sc in ("ordinary", "rain", "med", "fire3", "flood500", "quake", "stall"):
        for s in (0, 3, 7):
            ev = lambda: ordinary(None) if sc == "ordinary" else \
                FS._W["scen"][sc].make(np.random.default_rng([s, FS.SCEN_ORDER.index(sc)]))
            a = CoupledSim(s, [C.WAYMO], {"Waymo": BASE}, set(BASE), ev(), _W["feeder"], profiles=prof).run()
            b = ScaledSim(s, C.WAYMO["n_av"], BASE, ev(), _W["feeder"], prof, C.PORTS_PER_DEPOT, power="shared",
                          zone_pickup=False, series_stalls=False).run()
            ma, mb = a.metrics(), b.metrics()
            bad += any(abs(ma[k] - mb[k]) > 1e-9 for k in ma) or a.human_trip_delay != b.human_trip_delay
    print("ScaledSim equals CoupledSim on 21 test days" if not bad else f"{bad} of 21 days differ")
    return bad


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "run"
    if what == "run":
        run()
    elif what == "report":
        print(report().round(2).to_string(index=False))
    elif what == "check":
        sys.exit(check())
