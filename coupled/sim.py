"""
sim.py -- one simulated weekday with the grid layer and the traffic layer coupled.

    CoupledSim extends traffic/v3_time_of_day Sim (network, demand, BPR congestion, rows 1, 2, 4, 5)
    with:
      * GRID -> DEPOTS. Every minute the grid layer (IEEE 33-bus feeder, switching, AC power flow,
        curtailment) says how many MW each built depot can draw. 0 MW = depot dark (sessions
        interrupted, AVs re-route). 0 < MW < rated = PARTIAL CAPACITY: the available power is
        shared by the vehicles plugged in, so sessions run slower.
      * GRID -> SIGNALS. A road node whose feeder bus is dark (after switching) has dark traffic
        signals. Every edge touching it loses capacity (all-way-stop operation), with battery
        backup covering part of the first hours. Congestion follows automatically from BPR.
      * SEVERAL FLEETS. Each AV belongs to a company; each company sees only the depots in its
        access set (exclusive depots) or all of them (universal depots). Requests belong to a company.
      * DARK SIGNALS -> FLEET. An AV that crosses dark signals may ask the operator's remote-assistance agents
        to confirm, and stops in its lane until one is free (a queue per company). If long stops go on for
        55 min, the operator suspends the service.
      * NEW FAILURE MODES: rows 3/6 (major incident, >= 3 edges), 7 (fleet-wide stall), 7b (battery depletion blocks a lane until towed), 8 (AV
        obstructs incident clearance), and the scenario rows in scenarios.py.
    Rows 9 and 10 of v3 (independent per-depot outages) are replaced by the grid layer.
"""

import math
import random
from collections import defaultdict, deque
from heapq import heappop, heappush

import networkx as nx

from . import config as C
from .grid_link import GridLink, solve_grid  # noqa: F401
from av_traffic_sim_tod import EDGES, NODES, Params, Sim, ekey, load_profiles  # noqa: F401


def _poisson(rng, lam):
    if lam > 50:
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    L, k, prod = math.exp(-lam), 0, rng.random()
    while prod > L:
        k += 1
        prod *= rng.random()
    return k


class _Routes(dict):
    """start node -> (distances, paths), computed on first use from one minute's travel times."""

    def __init__(self, adj):
        super().__init__()
        self.adj = adj

    def __missing__(self, s):
        dist, seen, paths, c = {}, {s: 0}, {s: [s]}, 1
        fringe = [(0, 0, s)]
        while fringe:
            d, _, v = heappop(fringe)
            if v in dist:
                continue
            dist[v] = d
            for u, w in self.adj[v]:
                if u not in dist and (u not in seen or d + w < seen[u]):
                    seen[u] = d + w
                    heappush(fringe, (d + w, c, u))
                    c += 1
                    paths[u] = paths[v] + [u]
        self[s] = dist, paths
        return self[s]


class _Half:
    def __init__(self, routes, i):
        self.routes, self.i = routes, i

    def __getitem__(self, s):
        return self.routes[s][self.i]


class CoupledSim(Sim):
    def __init__(self, seed, fleets, access, built, events, feeder, signals=True, profiles=None, days=1):
        """
        fleets : [dict(name, n_av, requests_per_day)]   (first fleet = Waymo, the v3 demand stream)
        access : {company: set of depot nodes it may charge at}
        built  : set of built depot nodes
        events : one day of scenario events (scenarios.py)
        feeder : the Feeder, or a GridLink already solved for these events (solve_grid)
        days   : weekdays simulated back to back (the event starts on the first one)
        """
        self.days = days
        p = Params()
        p.hazards = ("1", "2", "4", "5")        # rows 9/10 now come from the grid layer
        p.mi_per_kwh = C.MI_PER_KWH
        p.n_av = sum(f["n_av"] for f in fleets)
        if C.VEHICLE_SCALE != 1:
            p.human_trips_per_day *= C.VEHICLE_SCALE
            p.capacity_vph = {k: v * C.VEHICLE_SCALE for k, v in p.capacity_vph.items()}
        p.av_requests_per_day = fleets[0]["requests_per_day"]
        p.chargers = frozenset(built)
        p.ports_per_charger = C.PORTS_PER_DEPOT
        p.rain_day = events["rain"]
        p.rain_capacity_factor, p.rain_incident_mult = C.RAIN_CAPACITY_FACTOR, C.RAIN_INCIDENT_MULT
        p.forced_blocks = list(events["blocks"])
        p.sim_minutes = 1440 * days
        if C.NODE_WEIGHTS:
            p.node_weights = dict(C.NODE_WEIGHTS)
        if C.MAX_TTI:
            p.max_tti = C.MAX_TTI
        super().__init__(p, seed, hazards_on=True, profiles=profiles)

        self.E = {}                     # (u, v) -> undirected key, miles, free-flow min, capacity, road class
        for u, v, cls in EDGES:
            e = self.g.edges[u, v]
            for a, b in ((u, v), (v, u)):
                self.E[a, b] = (ekey(u, v), e["miles"], e["ff"], p.capacity_vph[cls], cls)
        self._cf = {}                   # capacity factors of this minute; cleared whenever one can change
        self.companies = [f["name"] for f in fleets]
        self.access = {co: frozenset(access[co]) & p.chargers for co in self.companies}
        i = 0
        for f in fleets:
            for _ in range(f["n_av"]):
                av = self.avs[i]
                av.co, av.stall_until, av.retire_at, av.q_since = f["name"], -1, None, None
                i += 1
        # demand: fleet 0 = the v3 stream (identical across configurations); others added with own rng
        av_dem = defaultdict(list)
        for t, lst in self.av_demand.items():
            av_dem[t] += [(o, d, fleets[0]["name"]) for o, d in lst]
        for k, f in enumerate(fleets[1:], start=1):
            rng = random.Random(seed * 7919 + 100 + k)
            for hh in range(24 * days):
                for _ in range(_poisson(rng, f["requests_per_day"] * self.av_share[hh % 24])):
                    o, d = self._pick_od(rng)
                    av_dem[hh * 60 + rng.randrange(60)].append((o, d, f["name"]))
        self.av_demand = av_dem

        self.grid = feeder if isinstance(feeder, GridLink) else solve_grid(feeder, built, events["grid"], p.sim_minutes)
        self.signals_on = signals
        self.forced_caps = list(events["caps"])
        self.forced_stalls = list(events["stalls"])
        self.depot_mw = {n: C.DEPOT_RATED_MW for n in C.NODE_BUS}
        self.sig_dark = {}                          # node -> minute its signals went dark
        self.paused = {co: -1 for co in self.companies}
        self.ra_agents = {f["name"]: max(f["n_av"], 1) * C.RA_AGENTS_PER_AV for f in fleets}   # agent-minutes per minute
        self.ra_times = {co: deque() for co in self.companies}  # minutes of the last hour's requests
        self.ra_backlog = {co: 0.0 for co in self.companies}  # agent-minutes of requests waiting
        self.ra_over = {co: None for co in self.companies}    # minute since which the wait has been >= 2 min
        self.requests = []                          # every AV request, with its pickup minute if there is one
        self._amp_extra_last = 0
        # separate random streams so configuration-dependent draws never shift the shared ones
        self.r3 = random.Random(seed * 7919 + 23)       # rows 3 / 6 (configuration-independent)
        self.r_amp = random.Random(seed * 7919 + 29)    # row 8
        self.r_7b = random.Random(seed * 7919 + 31)     # row 7b
        self.r_stall = random.Random(seed * 7919 + 37)  # row 7 effects
        self.r_ra = random.Random(seed * 7919 + 41)     # remote-assistance requests at dark signals
        # extra bookkeeping
        self.amp_present = 0
        self.amp_events = 0
        self.queue_wait_min = 0.0
        self.sig_node_min = 0
        self.depot_dark_min = 0
        self.depot_partial_min = 0
        self.h_depot_frac = [0.0] * 24
        self.h_dark_nodes = [0.0] * 24
        self.stall_log = []
        self.crossings = self.ra_requests = self.ra_long = self.ra_retrieved = 0
        self.ra_wait_min = 0.0
        self.ra_vids = set()            # AVs that crossed a dark signal
        self.human_trip_delay = {}      # vid -> (departure minute, delay min); a seed gives the same vids in every run

    def _make_demand(self, rng):
        """Day 1 is v3's demand for this seed; later days are drawn the same way with their own random stream."""
        super()._make_demand(rng)
        hum, av = self.human_demand, self.av_demand
        for k in range(1, self.days):
            super()._make_demand(random.Random(self.seed * 7919 + 3 + 1_000_003 * k))
            for src, dst in ((self.human_demand, hum), (self.av_demand, av)):
                for t, lst in src.items():
                    dst[t + 1440 * k] = lst
        self.human_demand, self.av_demand = hum, av

    # ------------------------------------------------------------------ hazards
    def update_hazards(self):
        t = self.t
        dark_nodes, mw = self.grid.state(t)
        self.depot_mw = mw
        for n in self.p.chargers:
            if mw[n] <= 1e-9:
                if n not in self.dark:
                    self._dark(n, math.inf, "grid")
            elif n in self.dark and self.dark[n][1] == "grid":
                del self.dark[n]
        if self.signals_on:
            for n in dark_nodes:
                self.sig_dark.setdefault(n, t)
            for n in list(self.sig_dark):
                if n not in dark_nodes:
                    del self.sig_dark[n]
        for u, v, st, dur, f in self.forced_caps:
            if t == st:
                for de in ((u, v), (v, u)):
                    self.cap_events[de].append((t + dur, f, "scenario"))
        for co, st in self.forced_stalls:
            if t == st and co in self.companies:
                self.start_stall(co, "7")
        super().update_hazards()                       # expiry, forced blocks, rows 1, 2, 4, 5
        h = t // 60 % 24
        for row, hz in C.MULTI_EDGE_ROWS.items():      # rows 3 / 6
            tod = 24 * (self.h_vmt_share[h] if hz["driver"] == "human" else self.av_share[h])
            lam = hz["H"] * tod * (self.p.rain_incident_mult if self.p.rain_day else 1.0)
            if self.r3.random() < 1 - math.exp(-lam / 60):
                e = self.all_edges[self.r3.randrange(len(self.all_edges))]
                m, sd, lo, hi = C.MULTI_EDGE_DUR_H
                dur = min(max(self.r3.gauss(m, sd), lo), hi) * 60
                adj = [x for x in self.all_edges if x != e and set(x) & set(e)]
                div = self.r3.sample(adj, min(2, len(adj)))
                facs = [self.r3.uniform(*C.DIVERSION_FACTOR) for _ in div]
                extra = 0
                if e not in self.blocked:
                    self._block(e, dur, row)
                    extra = self._amp_extra_last           # row 8 extension, if any (fix a)
                for a, fac in zip(div, facs):
                    for de in (a, (a[1], a[0])):
                        self.cap_events[de].append((t + dur + extra, fac, row))
        if C.INCIDENTS_OFF:                            # paper_checks.py: what does each kind of incident cost?
            for de, lst in self.cap_events.items():
                if any(x[2] in C.INCIDENTS_OFF for x in lst):
                    self.cap_events[de] = [x for x in lst if x[2] not in C.INCIDENTS_OFF]
            self._cf.clear()

    def _block(self, e, dur, row):
        self._amp_extra_last = 0
        if C.INCIDENTS_OFF and row in C.INCIDENTS_OFF:
            return
        super()._block(e, dur, row)

    def _log_event(self, row, where, start, dur, factor, sep=" -> "):
        extra = 0
        self._amp_extra_last = 0
        if row in ("1", "2", "3") and isinstance(where, tuple):     # row 8 amplifier
            e = ekey(*where)
            if any(a.state == "driving" and a.edge and ekey(*a.edge) == e for a in self.avs):
                self.amp_present += 1
                if self.r_amp.random() < C.AMP_P_GIVEN_PRESENT:
                    extra = self.r_amp.choice(C.AMP_EXTRA_MIN)
                    self.amp_events += 1
                    if row == "1" and self.cap_events[where]:
                        end, f, r = self.cap_events[where][-1]
                        self.cap_events[where][-1] = (end + extra, f, r)
                    elif e in self.blocked:
                        end, r = self.blocked[e]
                        self.blocked[e] = (end + extra, r)
        self._amp_extra_last = extra
        super()._log_event(row, where, start, dur + extra, factor, sep)
        if extra:
            self.event_log[-1]["row8_extra_min"] = extra

    def start_stall(self, co, row):
        t = self.t
        self.paused[co] = max(self.paused[co], t + self.r_stall.uniform(*C.STALL_SUSPEND_H) * 60)
        n_tow = 0
        for av in self.avs:
            if av.co != co or av.state != "driving":
                continue
            if self.r_stall.random() < C.STALL_TOW_SHARE:
                d = self.r_stall.uniform(*C.STALL_TOW_MIN)
                av.stall_until, av.retire_at = t + d, t + d
                f = self.r_stall.uniform(0.35, 0.78)            # stalled in a lane [DOC Lindley]
                self.cap_events[av.edge].append((t + d, f, "7"))
                n_tow += 1
            else:
                av.stall_until = t + self.r_stall.uniform(*C.STALL_SHORT_MIN)
        self.stall_log.append(dict(company=co, minute=t, row=row, towed=n_tow,
                                   suspended_until=round(self.paused[co])))
        self.hourly[t // 60 % 24]["events_row_7"] += 1

    def update_agents(self):
        """Remote-assistance queue of each company, once a minute. Demand is the average over the last 60 min, as for road
        flows, because one model AV stands for many real ones whose requests are spread out:
            backlog(t) = max(0, backlog(t-1) + requests in the last hour x RA_HANDLE_MIN / 60 - agents)."""
        for co, q in self.ra_times.items():
            while q and q[0] <= self.t - 60:
                q.popleft()
            self.ra_backlog[co] = max(0.0, self.ra_backlog[co] + len(q) * C.RA_HANDLE_MIN / 60 - self.ra_agents[co])
            if self.ra_backlog[co] / self.ra_agents[co] < C.RA_LONG_STOP_MIN:
                self.ra_over[co] = None
            elif self.ra_over[co] is None:
                self.ra_over[co] = self.t
            elif self.t - self.ra_over[co] >= C.RA_SUSPEND_AFTER_MIN and self.paused[co] <= self.t:
                self.paused[co] = self.t + self.r_ra.uniform(*C.STALL_SUSPEND_H) * 60      # the operator stops the service
                self.stall_log.append(dict(company=co, minute=self.t, row="7 (dark signals)",
                                           suspended_until=round(self.paused[co])))
                self.hourly[self.t // 60 % 24]["events_row_7"] += 1

    def cross_dark_signals(self, av):
        """The AV enters a road. Each dark signal on the half next to a dark node may cost a request to the company's
        remote-assistance agents. The AV waits in its lane: backlog / agents minutes."""
        u, v = av.edge
        ed = self.g.edges[u, v]
        lam = 0.0
        for n in (u, v):
            if n in self.sig_dark:
                out = 1 - C.SIGNAL_BACKUP_SHARE if self.t - self.sig_dark[n] < C.SIGNAL_BACKUP_MIN else 1.0
                lam += out * C.SURFACE_SHARE[ed["cls"]] * ed["miles"] / 2 / C.SIGNAL_SPACING_MI
        if lam == 0:
            return
        self.crossings += lam
        self.ra_vids.add(av.vid)
        stop = 0.0
        for _ in range(_poisson(self.r_ra, lam * C.RA_REQUEST_P)):
            self.ra_times[av.co].append(self.t)
            wait = self.ra_backlog[av.co] / self.ra_agents[av.co]
            self.ra_requests += 1
            stop += wait
            if wait >= C.RA_LONG_STOP_MIN:
                self.ra_long += 1
                if self.r_ra.random() < C.RA_RETRIEVE_SHARE:          # fetched by hand; back RETURN_H later
                    self.ra_retrieved += 1
                    stop += self.r_ra.uniform(*C.STALL_TOW_MIN)
                    av.retire_at = max(self.t, av.stall_until) + stop
                    break
        if stop >= 0.5:
            self.ra_wait_min += stop
            av.stall_until = max(self.t, av.stall_until) + stop
            self.cap_events[av.edge].append((av.stall_until, self.r_ra.uniform(0.35, 0.78), "7"))  # lane blocked [DOC Lindley]
            self._cf.pop(av.edge, None)

    # ------------------------------------------------------------------ signals
    def cap_factor(self, u, v):
        f = self._cf.get((u, v))
        if f is None:
            f = self._cf[u, v] = self._cap_factor(u, v)
        return f

    def _cap_factor(self, u, v):
        # Fix (c): independent cuts on the same road compound (product), instead of v3's worst-one-wins.
        # Stopped AVs on one road are bottlenecks in series, so only the worst of them counts.
        key, _, _, _, cls = self.E[u, v]
        if key in self.blocked:
            return 0.0
        f = stop = 1.0
        for _, fac, row in self.cap_events[(u, v)]:
            if row == "7":
                stop = min(stop, fac)
            else:
                f *= fac
        f *= stop
        if self.p.rain_day:
            f *= self.p.rain_capacity_factor
        if f > 0 and self.sig_dark and (u in self.sig_dark or v in self.sig_dark):
            base = C.SIGNAL_FACTOR[cls]
            sf = 1.0
            for n in (u, v):
                if n in self.sig_dark:
                    x = base
                    if self.t - self.sig_dark[n] < C.SIGNAL_BACKUP_MIN:
                        x = 1 - (1 - base) * (1 - C.SIGNAL_BACKUP_SHARE)
                    sf = min(sf, x)
            f *= sf
        return f

    def travel_time(self, u, v):
        _, _, ff, cap, _ = self.E[u, v]
        tti = 1 + self.p.bpr_alpha * (len(self.entries[u, v]) / (cap * self.cap_factor(u, v))) ** self.p.bpr_beta
        return ff * min(tti, self.p.max_tti)

    def path_miles(self, path):
        return sum(self.E[a, b][1] for a, b in zip(path, path[1:]))

    def routes(self):
        """Fastest paths on open roads at this minute's travel times. v3's Sim.routes() with networkx's Dijkstra written out
        (same tie-breaking, identical paths); a start node's paths are worked out only when somebody asks for them."""
        if self._route_t != self.t:
            adj = {n: [] for n in NODES}
            for u, v, _ in EDGES:
                if ekey(u, v) not in self.blocked:
                    adj[u].append((v, self.travel_time(u, v)))
                    adj[v].append((u, self.travel_time(v, u)))
            r = _Routes(adj)
            self._dist, self._paths = _Half(r, 0), _Half(r, 1)
            self._route_t = self.t
        return self._dist, self._paths

    # ------------------------------------------------------------------ movement
    _plans = {}     # (from, to) -> free-flow path; the same network in every run

    def start_leg(self, veh, dest, leg):
        o = veh.node
        if (o, dest) not in self._plans:
            self._plans[o, dest] = nx.dijkstra_path(self.g, o, dest, weight="ff")
        veh.dest, veh.leg = dest, leg
        veh.trip_start, veh.trip_origin, veh.trip_ff = self.t, o, self.ff_min[o][dest]
        veh.planned = self._plans[o, dest]
        veh.reroutes, veh.stuck_min, veh.wait_min = 0, 0.0, 0.0
        if o == dest:
            self.leg_done(veh)
        else:
            self.take_next_edge(veh)

    def _tti(self, u, v, q, cf):
        return min(1 + self.p.bpr_alpha * (q / (self.E[u, v][3] * cf)) ** self.p.bpr_beta, self.p.max_tti)

    def take_next_edge(self, veh):
        u = veh.node
        route = self.routes()[1][u].get(veh.dest)
        if route is None:
            veh.state = "waiting"
            return
        exp = veh.planned[veh.planned.index(u):] if u in veh.planned else None
        if route != exp:
            veh.reroutes += 1
            veh.planned = route
        de = u, v = u, route[1]
        _, miles, ff, _, cls = self.E[de]
        q = self.entries[de]
        tt = self.travel_time(u, v)
        veh.edge_q, veh.edge_cf = len(q), self.cap_factor(u, v)     # flow and capacity the time was computed with
        q.append(self.t)
        hr = self.hourly[self.t // 60 % 24]
        hr["tti_sum"] += tt / ff
        hr["tti_n"] += 1
        self.cls_delay[cls] += tt - ff
        self.cls_miles[cls] += miles
        veh.edge, veh.edge_left, veh.edge_total, veh.state = de, tt, tt, "driving"
        if veh.is_av and self.sig_dark and C.RA_ON:
            self.cross_dark_signals(veh)

    def _rescale_for_capacity(self, veh, cf):
        """Fix (d): if the road's capacity factor changed since the car entered (incident, dark signals,
        cut lifted), stretch or shrink its remaining time by the ratio of BPR travel-time indices at the
        flow it entered with. Flow changes alone still do not touch cars already on the road (as in v3)."""
        u, v = veh.edge
        r = self._tti(u, v, veh.edge_q, cf) / self._tti(u, v, veh.edge_q, veh.edge_cf)
        veh.edge_left *= r
        veh.edge_total *= r
        veh.edge_cf = cf

    def _strand_on_edge(self, veh, miles_done):
        """Fix (b), row 7b: the AV runs out of energy part-way along the road and blocks a lane there."""
        veh.range_mi = 0.0
        self.vmt["av_pax" if veh.leg == "in_service" else "av_empty"] += miles_done
        veh.state = "stranded"
        veh.retire_at = self.t + C.TOW_7B_MIN[1]
        self.stranded.append(dict(av=veh.vid, minute=self.t, node=None,
                                  edge=f"{NODES[veh.edge[0]]} -> {NODES[veh.edge[1]]}", leg=veh.leg))
        if veh.req:
            self._log_request(veh.req, served=False, reason="vehicle stranded")
            veh.req = None
        fac, dur = self.r_7b.uniform(0.35, 0.78), self.r_7b.uniform(*C.TOW_7B_MIN)
        self.cap_events[veh.edge].append((self.t + dur, fac, "7b"))
        self._cf.pop(veh.edge, None)
        Sim._log_event(self, "7b", veh.edge, self.t, dur, fac)

    def advance(self, veh):
        """One minute of driving."""
        if veh.is_av and veh.stall_until > self.t:
            veh.stuck_min += 1
            return
        de = veh.edge
        key, miles, _, _, _ = self.E[de]
        if key in self.blocked:
            veh.stuck_min += 1
            return
        cf = self.cap_factor(*de)
        if cf > 0 and veh.edge_cf > 0 and abs(cf - veh.edge_cf) > 1e-9:
            self._rescale_for_capacity(veh, cf)
        veh.edge_left -= 1
        left = veh.edge_left
        if veh.is_av:
            done = miles if left <= 0.5 else miles * (1 - left / veh.edge_total)
            if veh.range_mi - done <= 0:
                self._strand_on_edge(veh, max(veh.range_mi, 0.0))
                return
        if left > 0.5:                       # arrive on the nearest whole minute
            return
        if veh.is_av:
            veh.range_mi -= miles
            self.vmt["av_pax" if veh.leg == "in_service" else "av_empty"] += miles
        else:
            self.vmt["human"] += miles
        veh.node, veh.edge = de[1], None
        if veh.node == veh.dest:
            self.leg_done(veh)
        else:
            self.take_next_edge(veh)

    def leg_done(self, veh):
        if not veh.is_av:
            self.human_trip_delay[veh.vid] = (veh.trip_start, self.t - veh.trip_start - veh.trip_ff)
        super().leg_done(veh)

    # ------------------------------------------------------------------ charging
    def depot_rate(self, n):
        base = self.p.charge_kwh_per_min * self.p.mi_per_kwh
        k = max(len(self.charging_at[n]), 1)
        return base * min(1.0, self.depot_mw.get(n, 0.0) / (k * C.PORT_MW))

    def nearest_charger(self, node, co=None):
        dist, _ = self.routes()
        best = None
        for c in sorted(self.working_chargers()):
            if co is not None and c not in self.access[co]:
                continue
            if c not in dist[node]:
                continue
            busy = len(self.charging_at[c]) + len(self.charge_queue[c])
            wait = max(0, busy - C.PORTS_PER_DEPOT + 1) * C.SESSION_MIN / C.PORTS_PER_DEPOT
            frac = self.depot_mw[c] / C.DEPOT_RATED_MW
            slow = C.SESSION_MIN * (1.0 / max(frac, 0.05) - 1.0)                 # partial power
            score = dist[node][c] + wait + slow
            if best is None or score < best[0]:
                best = (score, c)
        return best[1] if best else None

    def send_to_charger(self, av):
        c = self.nearest_charger(av.node, av.co)
        if c is None:
            av.state = "idle"
            return
        self.start_leg(av, c, "to_charger")

    def try_charge(self, av):
        n = av.node
        if n in self.dark or n not in self.p.chargers or n not in self.access[av.co]:
            self.send_to_charger(av)
            return
        if len(self.charging_at[n]) >= C.PORTS_PER_DEPOT:
            av.state, av.q_since = "charge_queue", self.t
            self.charge_queue[n].append(av.vid)
            return
        if av.q_since is not None:
            self.queue_wait_min += self.t - av.q_since
            av.q_since = None
        av.state = "charging"
        self.charging_at[n].add(av.vid)
        self.charge_log.append(dict(av=av.vid, company=av.co, node=NODES[n], start_min=self.t,
                                    range_before=round(av.range_mi, 1),
                                    depot_power_frac=round(self.depot_mw[n] / C.DEPOT_RATED_MW, 3)))

    def step_charging(self, av):
        n = av.node
        av.range_mi = min(self.p.av_max_range_mi, av.range_mi + self.depot_rate(n))
        if av.range_mi >= self.p.av_max_range_mi - 1e-6:
            self.charging_at[n].discard(av.vid)
            av.state, av.leg = "idle", None
            if self.charge_queue[n]:
                nxt_id = self.charge_queue[n].popleft()
                nxt = next(a for a in self.avs if a.vid == nxt_id)
                self.try_charge(nxt)

    # ------------------------------------------------------------------ dispatch
    def dispatch(self):
        dist, paths = self.routes()
        still = []
        for r in self.pending:
            if self.t - r["request_min"] > self.p.av_max_wait_min:
                self._log_request(r, served=False, reason="no vehicle within max wait")
                continue
            co, o, d = r["co"], r["origin"], r["dest"]
            if self.paused[co] > self.t or d not in dist[o]:
                still.append(r)
                continue
            c = self.nearest_charger(d, co)
            after = (self.path_miles(paths[d][c]) + self.p.av_reserve_mi) if c is not None \
                else self.p.av_charge_threshold_mi
            trip_mi = self.path_miles(paths[o][d]) + after
            best = None
            for av in self.avs:
                if av.co != co or av.state != "idle" or o not in dist[av.node]:
                    continue
                if av.range_mi < self.path_miles(paths[av.node][o]) + trip_mi:
                    continue
                cand = (dist[av.node][o], av.vid, av)
                if best is None or cand[:2] < best[:2]:
                    best = cand
            if best is None:
                still.append(r)
                continue
            av = best[2]
            r["assign_min"], r["av"] = self.t, av.vid
            av.req = r
            self.start_leg(av, o, "to_pickup")
        self.pending = still

    def _log_request(self, r, served, reason=""):
        super()._log_request(r, served, reason)
        self.av_log[-1]["co"] = r["co"]

    # ------------------------------------------------------------------ main loop
    def step(self):
        t = self.t
        for de in list(self.entries):
            q = self.entries[de]
            while q and q[0] <= t - 60:
                q.popleft()
        self.update_hazards()
        self._cf.clear()
        self.update_agents()
        for veh in self.humans + self.avs:
            if veh.is_av and veh.state == "towed" and t >= veh.retire_at + C.RETURN_H * 60:
                veh.state, veh.retire_at, veh.range_mi = "idle", None, self.p.av_max_range_mi     # back in service
                veh.node, veh.edge = min(self.access[veh.co]), None
            if veh.is_av and veh.retire_at is not None and t >= veh.retire_at and veh.state != "towed":
                if veh.req:
                    self._log_request(veh.req, served=False, reason="vehicle retrieved (row 7)")
                    veh.req = None
                veh.state, veh.edge = "towed", None
                continue
            if veh.state == "driving":
                self.advance(veh)
            elif veh.state == "waiting":
                veh.wait_min += 1
                self.take_next_edge(veh)
            elif veh.state == "charging":
                self.step_charging(veh)
            elif veh.state == "idle" and veh.is_av and veh.range_mi < self.p.av_charge_threshold_mi:
                self.send_to_charger(veh)
        self.humans = [h for h in self.humans if h.state != "done"]
        hh = t // 60 % 24
        for o, d in self.human_demand.get(t, []):
            veh = self._new_human(o)
            self.hourly[hh]["human_dep"] += 1
            self.start_leg(veh, d, "trip")
        for o, d, co in self.av_demand.get(t, []):
            self.pending.append(dict(request_min=t, origin=o, dest=d, co=co))
            self.requests.append(self.pending[-1])
            self.hourly[hh]["av_req"] += 1
        self.dispatch()
        # bookkeeping
        self.sig_node_min += len(self.sig_dark)
        fr = []
        for n in self.p.chargers:
            m = self.depot_mw[n]
            if m <= 1e-9:
                self.depot_dark_min += 1
            elif m < C.DEPOT_RATED_MW - 1e-6:
                self.depot_partial_min += 1
            fr.append(m / C.DEPOT_RATED_MW)
        self.h_depot_frac[hh] += (sum(fr) / len(fr)) / 60.0
        self.h_dark_nodes[hh] += len(self.grid.state(t)[0]) / 60.0
        self.t += 1

    def _new_human(self, o):
        from av_traffic_sim_tod import Veh
        veh = Veh(self.next_vid, False, o)
        self.next_vid += 1
        self.humans.append(veh)
        return veh

    # ------------------------------------------------------------------ outputs
    def metrics(self):
        s = self.summary()
        out = dict(
            human_trips=s["human_trips_completed"],
            human_delay_per_trip=s["human_total_delay_min"] / max(s["human_trips_completed"], 1),
            human_total_delay=s["human_total_delay_min"],
            mean_tti=sum(h["tti_sum"] for h in self.hourly) / max(sum(h["tti_n"] for h in self.hourly), 1),
            peak_tti=s["peak_hour_tti"],
            charge_sessions=len(self.charge_log),
            charge_queue_min=self.queue_wait_min,
            stranded=len(self.stranded),
            amp_present=self.amp_present, amp_events=self.amp_events,
            stall_events=len(self.stall_log),
            dark_signal_node_h=self.sig_node_min / 60.0,
            depot_dark_h=self.depot_dark_min / 60.0,
            depot_partial_h=self.depot_partial_min / 60.0,
        )
        out.update(dark_crossings=self.crossings, ra_requests=self.ra_requests, ra_long_stops=self.ra_long,
                   ra_retrieved=self.ra_retrieved, ra_stop_min=self.ra_wait_min, avs_at_dark_signals=len(self.ra_vids),
                   suspended_h=sum(min(self.p.sim_minutes, e["suspended_until"]) - e["minute"] for e in self.stall_log) / 60)
        last = self.p.sim_minutes - C.MAX_WAIT_MIN            # later requests have not had their 20 minutes
        for co in ["all"] + self.companies:
            rows = [r for r in self.requests if r["request_min"] < last and (co == "all" or r["co"] == co)]
            waits = [r["pickup_min"] - r["request_min"] for r in rows if "pickup_min" in r]
            n = max(len(rows), 1)
            out[f"{co}_requests"] = len(rows)
            out[f"{co}_picked_up"] = len(waits)
            out[f"{co}_on_time_pct"] = 100.0 * sum(w <= C.MAX_WAIT_MIN for w in waits) / n
            out[f"{co}_never_pct"] = 100.0 * (len(rows) - len(waits)) / n
            out[f"{co}_rider_wait"] = (sum(min(w, C.MAX_WAIT_MIN) for w in waits)
                                       + C.MAX_WAIT_MIN * (len(rows) - len(waits))) / n
            out[f"{co}_wait_uncapped"] = (sum(waits) + C.MAX_WAIT_MIN * (len(rows) - len(waits))) / n
        return out

    def by_hour(self):
        """Per hour from the start of the run: requests, requests picked up within 20 min, human trips, their delay (min)."""
        H = 24 * self.days
        req, ok, trips, delay = [0] * H, [0] * H, [0] * H, [0.0] * H
        for r in self.requests:
            h = r["request_min"] // 60
            req[h] += 1
            ok[h] += "pickup_min" in r and r["pickup_min"] - r["request_min"] <= C.MAX_WAIT_MIN
        for t0, d in self.human_trip_delay.values():
            trips[t0 // 60] += 1
            delay[t0 // 60] += d
        return dict(requests=req, on_time=ok, trips=trips, delay=[round(x, 2) for x in delay])

    def hourly_series(self):
        return [dict(hour=h, depot_power_frac=round(self.h_depot_frac[h], 3),
                     dark_signal_nodes=round(self.h_dark_nodes[h], 2),
                     mean_tti=round(d["tti_sum"] / d["tti_n"], 3) if d["tti_n"] else None,
                     human_delay=round(d["human_delay"] / d["human_done"], 2) if d["human_done"] else None,
                     av_wait=round(d["av_wait"] / d["av_served"], 2) if d["av_served"] else None,
                     av_unserved=int(d["av_unserved"]), av_requests=int(d["av_req"]))
                for h, d in enumerate(self.hourly)]
