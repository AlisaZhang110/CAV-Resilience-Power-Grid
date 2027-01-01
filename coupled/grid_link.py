"""
grid_link.py -- the grid layer's side of the coupling: which nodes are dark, and how much power each depot gets, by minute.

The coupling is one-way (grid -> roads and fleets), so a day's grid states are worked out first and then read by the
traffic simulation. Each utility (config.UTILITIES) has its own copy of the IEEE 33-bus feeder:

  1. collect the outages active on each utility's feeder;
  2. before SWITCH_MIN minutes have passed since the latest unexpected fault, everything downstream of a fault is dark;
  3. after that, up to 2 tie switches close and re-feed what they can within the voltage and line limits;
  4. depots get what is left (AC power flow + curtailment). Depots always ask for their rated power.

`segments` is a list of (first minute, dark nodes, {node: MW}); it holds until the next one starts.
"""
import math
from bisect import bisect_right

from . import config as C


class GridLink:
    def __init__(self, segments):
        self.segments = segments
        self._starts = [s[0] for s in segments]

    def state(self, t):
        _, dark, mw = self.segments[bisect_right(self._starts, t) - 1]
        return dark, mw


def feeder_state(feeder, utility, lines, buses, sub, demand, switching):
    """(dark nodes, {node: MW}) of one utility's nodes for one outage situation on its feeder."""
    nodes = C.UTILITIES[utility]
    dem = {f"N{n}": (demand[n] if n in nodes else 0.0) for n in C.NODE_BUS}
    fs = feeder.solve(lines, buses, sub, dem, switching=switching)
    return ([n for n in nodes if C.NODE_BUS[n] in fs.buses_dark],
            {n: fs.depots[f"N{n}"]["deliverable_mw"] for n in nodes})


def solve_grid(feeder, built, events, horizon_min=1440, demand=None):
    """GridLink for one list of HazardEvents. demand: {node: MW}; default = rated power at every built depot."""
    demand = demand or {n: (C.DEPOT_RATED_MW if n in built else 0.0) for n in C.NODE_BUS}
    ev = [(math.ceil(e.start_h * 60), math.ceil((e.start_h + e.duration_h) * 60), e) for e in events]
    cuts = {0}
    for a, b, e in ev:
        cuts |= {a, b} | (set() if e.prepared else {a + C.SWITCH_MIN})
    segs = []
    for t in sorted(c for c in cuts if 0 <= c < horizon_min):
        dark, mw = [], {}
        for u in C.UTILITIES:
            act = [(a, e) for a, b, e in ev if a <= t < b and (not e.utilities or u in e.utilities)]
            lines = frozenset(x for _, e in act for x in e.lines)
            buses = frozenset(x for _, e in act for x in e.buses)
            sub = not any(e.substation for _, e in act)
            last = max((a for a, e in act if not e.prepared), default=-10 ** 9)
            d, m = feeder_state(feeder, u, lines, buses, sub, demand, t - last >= C.SWITCH_MIN)
            dark += d
            mw.update(m)
        seg = (t, frozenset(dark), mw)
        if not segs or segs[-1][1:] != seg[1:]:
            segs.append(seg)
    return GridLink(segs)
