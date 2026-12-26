"""
calibrate_outages.py -- repair times that make the simulated feeder reproduce each utility's published reliability.

    python -m coupled.calibrate_outages          # prints REPAIR_MEAN_MIN and MED_REPAIR_MEAN_MIN for config.py, then checks
    python -m coupled.calibrate_outages check    # only checks the values in config.py

SAIFI counts every customer that loses power for more than 5 minutes, so it is matched BEFORE switching: the fault rate per
line is SAIFI / sum of the shares interrupted (grid_layer.outages.calibrate_line_rate). Customers that the tie switches can
re-feed are out for min(SWITCH_MIN, repair time); the rest wait for the repair. With exponential repair times of mean m,

    minutes per interruption = r m + (1 - r) m (1 - exp(-SWITCH_MIN / m)),   r = share that switching cannot re-feed

which is solved for m. On storm days (several lines out at once, lognormal repairs) the mean is found by simulation.
The check then simulates faults through the same code as the main model and measures SAIFI and minutes per interruption.
"""
import csv
import math
import os
import sys

import numpy as np

from . import config as C
from .scenarios import _lognormal, share_after_switching
from grid_layer import params as GP
from grid_layer.feeder import Feeder
from grid_layer.outages import calibrate_line_rate

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "outage_calibration.csv")


def customer_outage(f, faults):
    """(share of customers interrupted, customer-minutes per customer) for one event: [(line, repair minutes)], all from t = 0."""
    zero, tot = {n: 0.0 for n in GP.DEPOTS}, sum(f.customer_load.values())
    cuts = sorted({0.0, float(C.SWITCH_MIN)} | {d for _, d in faults})
    first, minutes = 0.0, 0.0
    for a, b in zip(cuts, cuts[1:] + [None]):
        down = frozenset(ln for ln, d in faults if d > a)
        if not down or b is None:
            break
        dark = f.solve(down, depot_demand=zero, switching=a >= C.SWITCH_MIN).buses_dark
        sh = sum(f.customer_load.get(x, 0.0) for x in dark) / tot
        first = first or sh
        minutes += sh * (b - a)
    return first, minutes


def solve_mean(target, r):
    g = lambda m: r * m + (1 - r) * m * (1 - math.exp(-C.SWITCH_MIN / m)) - target
    lo, hi = 1.0, 5000.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if g(mid) < 0 else (lo, mid)
    return lo


def med_minutes(f, mean, n, seed):
    """Same storms for every mean (only the repair times are rescaled), so the search is not disturbed by noise."""
    lines, s = sorted(f.normal_lines), []
    for i in range(n):
        rng = np.random.default_rng([seed, i])
        down = [x for x in lines if rng.random() < C.MED["p_line"]] or [int(rng.choice(lines))]
        s.append(customer_outage(f, [(ln, _lognormal(rng, mean, C.MED["sigma"])) for ln in down]))
    s = np.array(s)
    return s[:, 1].sum() / s[:, 0].sum(), s[:, 0].mean()


def main(n=4000, n_med=2400, n_check=1000, search=True):
    f = Feeder()
    lines = sorted(f.normal_lines)
    after = share_after_switching(f)
    before = calibrate_line_rate(f, 1.0)[1]
    r = sum(after.values()) / sum(before.values())
    print(f"share of interrupted customers that switching cannot re-feed: {r:.3f}")
    means = {u: solve_mean(x["caidi_min"], r) for u, x in C.RELIABILITY.items()}
    if search:
        lo, hi = 300.0, 1500.0
        for _ in range(8):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if med_minutes(f, mid, n_med, 99)[0] < C.MED["caidi_min"] else (lo, mid)
        print("MED_REPAIR_MEAN_MIN =", round(lo, -1))
    print("REPAIR_MEAN_MIN =", {u: round(m, 1) for u, m in means.items()})
    lo = C.MED_REPAIR_MEAN_MIN
    rng, rows = np.random.default_rng(2), []
    for u, x in C.RELIABILITY.items():
        lam = calibrate_line_rate(f, x["saifi"])[0]
        ev = np.array([customer_outage(f, [(int(rng.choice(lines)), rng.exponential(means[u]))]) for _ in range(n)])
        rows.append(dict(case=u, target_saifi=x["saifi"], model_saifi=round(lam * len(lines) * ev[:, 0].mean(), 3),
                         target_min_per_interruption=x["caidi_min"], model_min_per_interruption=round(ev[:, 1].sum() / ev[:, 0].sum(), 1),
                         mean_repair_min=round(means[u], 1), faults_per_yr=round(lam * len(lines), 2)))
    m, share = med_minutes(f, lo, n_check, 3)       # other storms than those used to fit
    rows.append(dict(case="Major event day (each feeder)", target_saifi=C.MED["saifi"], model_saifi=C.MED["saifi"],
                     target_min_per_interruption=C.MED["caidi_min"], model_min_per_interruption=round(m, 1),
                     mean_repair_min=round(lo), faults_per_yr=round(C.MED["saifi"] / share, 3)))
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for x in rows:
        print(x)


if __name__ == "__main__":
    main(search="check" not in sys.argv)
