"""
empty_miles_check.py -- model empty-mile share vs Waymo's CPUC-reported miles (Abdelhalim 2026, Findings).

Runs ordinary weekdays (2.0 mi/kWh, 35-min session patch from feeder_sensitivity) and splits AV miles by leg:
  in_service (rider on board)  ~ CPUC P3
  to_pickup                    ~ CPUC P2
  to_charger                   ~ part of CPUC P1 (repositioning / awaiting / non-service travel)
The model has no cruising or rebalancing, so idle AVs wait where they are and add no miles.

    python -m coupled.empty_miles_check
"""
import os
from collections import defaultdict
from multiprocessing import Pool

import pandas as pd

from . import config as C
from . import feeder_sensitivity as FS

LAYOUTS = {"base": tuple(C.EXISTING_DEPOTS), "+6": tuple(C.EXISTING_DEPOTS) + (6,)}
N = 30


def run_one(args):
    lay, seed = args
    from .scenarios import ordinary
    from .sim import CoupledSim

    class LegSim(CoupledSim):
        def advance(self, veh):
            leg = veh.leg if getattr(veh, "is_av", False) else None
            before = self.vmt["av_pax"] + self.vmt["av_empty"]
            super().advance(veh)
            if leg is not None:
                self.leg_miles[leg] += self.vmt["av_pax"] + self.vmt["av_empty"] - before

    built = LAYOUTS[lay]
    sim = LegSim(seed, [C.WAYMO], {"Waymo": built}, set(built), ordinary(None), FS._W["feeders"]["M0"],
                 profiles=FS._W["prof"])
    sim.leg_miles = defaultdict(float)
    sim.run()
    m = sim.metrics()
    served = sum(1 for r in sim.av_log if r["served"])
    out = dict(layout=lay, seed=seed, served=served, **{f"mi_{k}": v for k, v in sim.leg_miles.items()},
               rider_wait=m["all_rider_wait"])
    return out


def _init():
    FS._init()
    FS._feeder("M0", FS.M0)


if __name__ == "__main__":
    with Pool(2, initializer=_init) as p:
        rows = p.map(run_one, [(l, s) for l in LAYOUTS for s in range(N)])
    d = pd.DataFrame(rows).fillna(0.0)
    d.to_csv(os.path.join(FS.RES, "empty_miles_runs.csv"), index=False)
    g = d.groupby("layout")[["served", "mi_in_service", "mi_to_pickup", "mi_to_charger"]].sum()
    tot = g[["mi_in_service", "mi_to_pickup", "mi_to_charger"]].sum(axis=1)
    s = pd.DataFrame({"share_with_rider_pct": 100 * g.mi_in_service / tot,
                      "share_to_pickup_pct": 100 * g.mi_to_pickup / tot,
                      "share_to_charger_pct": 100 * g.mi_to_charger / tot,
                      "empty_mi_per_trip": (g.mi_to_pickup + g.mi_to_charger) / g.served,
                      "pickup_mi_per_trip": g.mi_to_pickup / g.served,
                      "rider_mi_per_trip": g.mi_in_service / g.served,
                      "trips_per_day": g.served / N}).round(3)
    s.to_csv(os.path.join(FS.RES, "empty_miles_summary.csv"))
    print(s.to_string())
