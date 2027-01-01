"""
calibrate_ra.py -- agent-minutes per remote-assistance request, from a replay of San Francisco, Dec 20, 2025.

    python -m coupled.calibrate_ra

What happened [SRC: Waymo CPUC filing, Jan 30, 2026]: about a third of the city lost power; between noon and 11 pm, 829 AVs
operated in the outage area and stopped 1,593 times for 2 min or more = 1.9 per AV. Requests to the agents surged at about
5 pm and the service was suspended at about 5:55 pm.

Replay: signals are dark at 3 of the 10 nodes from noon to 11 pm (a new random set of 3 per day), depots keep their power,
everything else is an ordinary weekday. RA_HANDLE_MIN is the only free number. It is chosen so that the median replay day
suspends the service at 17.9 h (5:55 pm). The number of long stops per AV is NOT fitted: it is the check. The model gives
fewer than the 1.9 reported; no value of RA_HANDLE_MIN reaches 1.9, because a longer queue also stops the service sooner.
Part of the gap is that Waymo's count includes stops with other causes, such as congestion.
"""
import csv
import os

import numpy as np

from . import config as C
from . import experiments as X
from .scenarios import _empty

REPORTED = 1593 / 829
OUT = os.path.join(X.RES, "ra_calibration.csv")


def jobs(handles, seeds):
    full = {n: (C.DEPOT_RATED_MW if n in X.BASE else 0.0) for n in C.NODE_BUS}
    out = []
    for h in handles:
        for s in seeds:
            dark = frozenset(int(x) for x in np.random.default_rng(s).choice(list(C.NODE_BUS), 3, replace=False))
            segs = [(0, frozenset(), full), (720, dark, full), (1380, frozenset(), full)]
            out.append(X.job("ra", "base", "main", "replay", s, X.BASE, events=_empty(), solved=segs, probe=True,
                             config=dict(RA_HANDLE_MIN=h)))
    return out


def row(h, m):
    at = [x["_stalls"][0]["minute"] / 60 if x["_stalls"] else 24.0 for x in m]       # 24 = not suspended that day
    q = np.percentile(at, [25, 50, 75])
    n = lambda k: sum(x[k] for x in m)
    return dict(handle_min=h, days=len(m), days_suspended_pct=round(100 * np.mean(np.array(at) < 24), 1),
                suspended_at_h=round(q[1], 2), at_q25=round(q[0], 2), at_q75=round(q[2], 2),
                long_stops_per_av=round(n("ra_long_stops") / n("avs_at_dark_signals"), 3),
                long_stops_per_crossing=round(n("ra_long_stops") / n("dark_crossings"), 3),
                requests_per_crossing=round(n("ra_requests") / n("dark_crossings"), 3))


def main(n=300, handles=(1, 2, 2.25, 2.5, 2.75, 3, 4, 8)):
    js = jobs(handles, range(n))
    res = X.run_days(js, name="replay")
    rows = [row(h, res[i * n:(i + 1) * n]) for i, h in enumerate(handles)]
    for r in rows:
        print(r)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"target: service suspended at 17.9 h; check: {REPORTED:.2f} long stops per AV reported")


if __name__ == "__main__":
    main()
