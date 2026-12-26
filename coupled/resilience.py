"""
resilience.py -- how much service is lost after an event, and how long it takes to come back.

Four weekdays are simulated back to back with the event on the first one, next to the same four weekdays without it (same
seed, same depots). Performance Q in hour k after the event starts:

    Q(k) = riders picked up within 20 min with the event / the same without it          (summed over the simulated events)

From the curve, as in the resilience triangle of Bruneau et al. (2003):
    lost service   = sum over 72 h of (1 - Q)         in hours of full service
    lowest point   = min Q  (3-hour moving average)
    recovery time  = hours until the 3-hour average of Q is back at 90% for good; "> 72" if it is not

    python -m coupled.resilience            # runs, then tables -> results/resilience*.csv and figure -> figures/fig21
    python -m coupled.resilience report
"""
import os
import sys

import numpy as np
import pandas as pd

from . import config as C
from . import experiments as X

DAYS, HOURS, N = 4, 72, 100
SCENS = ["line_fault", "med", "psps", "fire3", "quake", "stall"]
LAYOUTS = [("base", X.BASE), ("+6", X.BASE + (6,)), ("+9", X.BASE + (9,))]
OUT = os.path.join(X.RES, "resilience_runs.csv")


def onset_h(ev):
    """Hour of day 1 in which the event starts."""
    t = [e.start_h * 60 for e in ev["grid"]] + [b[2] for b in ev["blocks"]] + [s[1] for s in ev["stalls"]]
    return int(min(t) // 60)


def run():
    X._init(DAYS)                                            # only to read each event's start
    start = {(sc, s): onset_h(X.events_for(sc, s, DAYS)) for sc in SCENS for s in range(N)}
    jobs = [X.job("resilience", name, "main", sc, s, built, days=DAYS, by_hour=True)
            for name, built in LAYOUTS for sc in ["ordinary"] + SCENS for s in range(N)]
    res = X.run_days(jobs, name="resilience", days=DAYS, save=os.environ.get("CAV_SAVE"))
    hours = {(j["config_name"], j["scenario"], j["seed"]): m["_by_hour"]["on_time"] for j, m in zip(jobs, res)}
    rows = []
    for (cfg, sc, s), ok in hours.items():
        if sc == "ordinary":
            continue
        a, ref = start[sc, s], hours[cfg, "ordinary", s]
        rows.append(dict(config=cfg, scenario=sc, seed=s, onset_h=a,
                         **{f"case_{k:02d}": ok[a + k] for k in range(HOURS)},
                         **{f"ref_{k:02d}": ref[a + k] for k in range(HOURS)}))
    pd.DataFrame(rows).sort_values(["config", "scenario", "seed"]).to_csv(OUT, index=False, lineterminator="\n")


def smooth(q):
    """3-hour moving average along the last axis (shorter at the ends)."""
    k = np.ones(3)
    f = lambda x: np.convolve(x, k, "same") / np.convolve(np.ones_like(x), k, "same")
    return np.apply_along_axis(f, -1, q)


def summarize(case, ref):
    """case, ref: (..., 72) pickups summed over events. Returns lost service (h), lowest Q, recovery time (h)."""
    q = smooth(case) / smooth(ref)
    lost = (1 - case.sum(-1) / ref.sum(-1)) * HOURS          # weights every hour by its riders
    below = q < 0.9
    last = np.where(below.any(-1), HOURS - np.argmax(below[..., ::-1], axis=-1), 0)
    return lost, q.min(-1), last


def report():
    df = pd.read_csv(OUT)
    ca, re = [f"case_{k:02d}" for k in range(HOURS)], [f"ref_{k:02d}" for k in range(HOURS)]
    rng, rows, curves = np.random.default_rng(2026), [], []
    for sc in SCENS:
        idx = rng.integers(N, size=(2000, N))
        arr = {c: (d[ca].to_numpy(float), d[re].to_numpy(float)) for c, d in df[df.scenario == sc].groupby("config")}
        boot = {c: summarize(a[idx].sum(1), b[idx].sum(1)) for c, (a, b) in arr.items()}
        for c, (a, b) in arr.items():
            lost, low, rec = summarize(a.sum(0), b.sum(0))
            ci = lambda x: np.percentile(x, [2.5, 97.5])
            l, w, r = (ci(x) for x in boot[c])
            g = ci(boot[c][0] - boot["base"][0])
            rows.append(dict(scenario=sc, config=c, events=len(a), lost_service_h=lost, lost_lo=l[0], lost_hi=l[1],
                             d_lost_vs_base=lost - summarize(arr["base"][0].sum(0), arr["base"][1].sum(0))[0],
                             d_lo=g[0], d_hi=g[1], lowest_pct=100 * low, recovery_h=int(rec), rec_lo=r[0], rec_hi=r[1]))
            curves.append(pd.DataFrame(dict(scenario=sc, config=c, hour=range(HOURS),
                                            Q=smooth(a.sum(0)) / smooth(b.sum(0)))))
    t, cv = pd.DataFrame(rows), pd.concat(curves)
    t.round(3).to_csv(os.path.join(X.RES, "resilience.csv"), index=False, lineterminator="\n")
    cv.round(4).to_csv(os.path.join(X.RES, "resilience_curves.csv"), index=False, lineterminator="\n")
    return t, cv


if __name__ == "__main__":
    if "report" not in sys.argv:
        run()
    t_, _ = report()
    print(t_.round(2).to_string(index=False))
