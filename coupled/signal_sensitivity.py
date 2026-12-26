"""
signal_sensitivity.py -- how much does the dark-signal delay depend on the assumed capacity factor?

A road touching a node with dark signals keeps SIGNAL_FACTOR["art"] of its capacity (arterials; 0.40 in the model). The
all-way-stop literature behind it supports about 0.2-0.3, and 0.40 allows for officers and turn bays (config.py). This
script reruns major event, PSPS and earthquake days (existing 4 depots, no fleet stall) with 0.2, 0.3, 0.4 and 0.6 and
reports the change in human-driver delay from the same days with the signals working. Freeway factor (0.85) unchanged.

    python -m coupled.signal_sensitivity
"""
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import config as C
from . import feeder_sensitivity as FS
from .traffic_metric import matched_hours

FACTORS = (0.2, 0.3, 0.4, 0.6)
SCEN = ("med", "psps", "quake")


def one(job):
    from .sim import CoupledSim
    scen, seed = job
    feeder = FS._feeder("M0", FS.M0)
    C.STALL_ON_DARK_SIGNALS = False
    base, rows = None, []
    for f in (None,) + FACTORS:
        C.SIGNAL_FACTOR["art"] = f or 1.0
        ev = FS._W["scen"][scen].make(np.random.default_rng([seed, FS.SCEN_ORDER.index(scen)]))
        s = CoupledSim(seed, [C.WAYMO], {"Waymo": FS.BASE}, set(FS.BASE), ev, feeder, signals=f is not None,
                       profiles=FS._W["prof"]).run().human_trip_delay
        base = base or s
        e, b, _, lost = matched_hours(s, base)
        rows.append(dict(scenario=scen, seed=seed, art_factor=f or 1.0, extra_min=float(e.sum()), base_min=float(b.sum()),
                         unfinished=lost))
    return rows


if __name__ == "__main__":
    with Pool(2, initializer=FS._init) as p:
        d = pd.DataFrame([r for x in p.imap_unordered(one, [(sc, s) for sc in SCEN for s in range(FS.N_SCEN)]) for r in x])
    rng, out = np.random.default_rng(2026), []
    for (sc, f), g in d[d.art_factor < 1].groupby(["scenario", "art_factor"]):
        e, b = g.sort_values("seed").extra_min.to_numpy(), g.sort_values("seed").base_min.to_numpy()
        i = rng.integers(len(e), size=(2000, len(e)))
        bs = 100 * e[i].sum(1) / b[i].sum(1)
        out.append(dict(scenario=sc, art_factor=f, days=len(e), delay_change_pct=round(100 * e.sum() / b.sum(), 1),
                        lo=round(np.percentile(bs, 2.5), 1), hi=round(np.percentile(bs, 97.5), 1)))
    t = pd.DataFrame(out)
    t.to_csv(os.path.join(FS.RES, "signal_sensitivity.csv"), index=False)
    print(t.to_string(index=False))
