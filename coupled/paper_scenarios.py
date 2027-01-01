"""
paper_scenarios.py -- the three scenarios of the paper, all at one vehicle scale: 1 model AV = 10 real ones.

  1  Resilience under multiple hazards: fleet A (900 AVs), the four existing depots; what happens when things fail?
  2  A new depot: fleet A, four depots plus one of six sites; where should it go?
  3  Depot sharing: fleets B (500) and then C (50) enter; how should depots be shared?

Scenario 3 adds two depots, at the two best sites of scenario 2. Every strategy uses the same six depots; only access differs:
    own        each fleet charges only at its own: A the four existing ones; B both new ones, or the first once C is there; C the second
    newcomers  A keeps its four; B and C share the two new ones
    all        every fleet may use all six
30 chargers per depot (config.REAL_CHARGERS_PER_DEPOT); variant "lean": 20.

The main model has 1 model AV = 60 real ones. config.VEHICLE_SCALE = 6 draws the same city with six times the vehicles and road
capacity, so that fleet C is five vehicles and not one. The remote-assistance time is calibrated again at this scale (calibrate).

    python -m coupled.paper_scenarios calibrate | sites | resilience | paths | fleets | report
"""
import os
import sys

import numpy as np
import pandas as pd

from . import config as C
from . import experiments as X
from . import resilience as R

S = 6
REAL_PER_MODEL_AV = 60 // S
PORTS = C.REAL_CHARGERS_PER_DEPOT // REAL_PER_MODEL_AV                  # 3: 30 real chargers per depot
CFG = dict(VEHICLE_SCALE=S, PORTS_PER_DEPOT=PORTS, PORT_MW=C.DEPOT_RATED_MW / PORTS,     # the depot draws the same MW; an AV charges at 108 kW
           RA_HANDLE_MIN=C.RA_HANDLE_MIN_FINE, AMP_P_GIVEN_PRESENT=C.AMP_PER_AV_YEAR * C.REAL_FLEETS["A"] / (365 * 96))      # row 8: 96 incidents a day start with an AV on the road
LEAN = dict(CFG, PORTS_PER_DEPOT=2, PORT_MW=C.DEPOT_RATED_MW / 2)
LEAN_SCEN = ("ordinary", "med", "psps", "quake")
NEW = (9, 6)                                             # the two best sites of scenario 2
SIX = X.BASE + NEW
CODE = {"A": C.WAYMO["name"], "B": "B", "C": "C"}       # the connectivity-loss event stops the fleet with A's name in the code


def fleet(k):
    n = C.REAL_FLEETS[k] // REAL_PER_MODEL_AV
    return dict(name=CODE[k], n_av=n, requests_per_day=round(C.REQUESTS_PER_AV_DAY * n))


def layouts():
    """(stage, strategy, built depots, {fleet: depots it may use})"""
    A4 = X.BASE
    return [("A+B", "own", SIX, {"A": A4, "B": NEW}),
            ("A+B", "all", SIX, {"A": SIX, "B": SIX}),
            ("A+B+C", "own", SIX, {"A": A4, "B": NEW[:1], "C": NEW[1:]}),
            ("A+B+C", "newcomers", SIX, {"A": A4, "B": NEW, "C": NEW}),
            ("A+B+C", "all", SIX, {"A": SIX, "B": SIX, "C": SIX})]


def site_jobs(n_ord=40, n_scen=20):
    return [X.job("paper_sites", f"+{c}" if c else "base", "main", sc, s, X.BASE + ((c,) if c else ()), [fleet("A")],
                  tags=dict(new_site=c or ""), config=CFG, trips=True)
            for c in (0,) + tuple(C.CANDIDATE_SITES) for sc in X.SCEN_ORDER
            for s in range(n_ord if sc == "ordinary" else n_scen)]


def path_jobs(n_scen=20):
    """The 8 on/off combinations of depot power, slower roads and stopped AVs (experiments.ablation_jobs) at this scale."""
    out = X.ablation_jobs(n_scen)
    for j in out:
        j.update(experiment="paper_paths", fleets=[fleet("A")], config={**CFG, **j.get("config", {})})
    return out


def fleet_jobs(n_ord=40, n_scen=20):
    out = []
    for var, cfg, scens in (("main", CFG, X.SCEN_ORDER), ("lean", LEAN, LEAN_SCEN)):
        for stage, strat, built, acc in layouts():
            for sc in scens:
                for s in range(n_ord if sc == "ordinary" and var == "main" else n_scen):
                    out.append(X.job("paper_fleets", f"{stage}:{strat}", var, sc, s, built, [fleet(k) for k in stage.split("+")],
                                     {CODE[k]: v for k, v in acc.items()}, dict(stage=stage, strategy=strat), config=cfg))
    return out


def resilience_run(n=30):
    """resilience.run() for fleet A and the existing depots at this scale."""
    X._init(R.DAYS)
    start = {(sc, s): R.onset_h(X.events_for(sc, s, R.DAYS)) for sc in R.SCENS for s in range(n)}
    jobs = [X.job("resilience", "base", "main", sc, s, X.BASE, [fleet("A")], days=R.DAYS, by_hour=True, config=CFG)
            for sc in ["ordinary"] + R.SCENS for s in range(n)]
    res = X.run_days(jobs, name="paper_resilience", days=R.DAYS, save=os.environ.get("CAV_SAVE"))
    h = {(j["scenario"], j["seed"]): m["_by_hour"]["on_time"] for j, m in zip(jobs, res)}
    rows = [dict(config="base", scenario=sc, seed=s, onset_h=start[sc, s],
                 **{f"case_{k:02d}": h[sc, s][start[sc, s] + k] for k in range(R.HOURS)},
                 **{f"ref_{k:02d}": h["ordinary", s][start[sc, s] + k] for k in range(R.HOURS)}) for sc in R.SCENS for s in range(n)]
    pd.DataFrame(rows).to_csv(os.path.join(X.RES, "paper_resilience_runs.csv"), index=False, lineterminator="\n")


def calibrate(handles, n=600):
    from . import calibrate_ra as K
    js = K.jobs(handles, range(n))
    for j in js:
        j.update(config={**CFG, **j["config"]}, fleets=[fleet("A")], access={CODE["A"]: X.BASE})
    res = X.run_days(js, name="replay")
    for i, h in enumerate(handles):
        print(K.row(h, res[i * n:(i + 1) * n]))


# ------------------------------------------------------------------ report
COLS = {"all": "All", CODE["A"]: "A", "B": "B", "C": "C"}


def weights():
    from grid_layer.feeder import Feeder
    from .scenarios import build_scenarios
    return {k: v.rate_per_yr * v.days / 365 for k, v in build_scenarios(Feeder()).items()}


def annual(d, col, w):
    """(value, 95% half-width) over a year; d: one row per (scenario, seed)."""
    g = d.groupby("scenario")[col]
    m, v = g.mean(), g.var() / g.count()
    o = 1 - sum(w.values())
    return o * m["ordinary"] + sum(w[k] * m[k] for k in w), 1.96 * np.sqrt(o ** 2 * v["ordinary"] + sum(w[k] ** 2 * v[k] for k in w))


def paired(d, by, a, b, col):
    """Rows of a minus rows of b, same scenario and seed."""
    k = ["scenario", "seed"]
    x, y = (d[d[by] == z].set_index(k)[col] for z in (a, b))
    return (x - y).rename(col).reset_index()


def report():
    from itertools import combinations
    from math import factorial
    w, L = weights(), ["# The three scenarios of the paper", "", "From `python -m coupled.paper_scenarios report`. 1 model AV = 10 real AVs. ± = 95% interval.", ""]
    rd = lambda n: pd.read_csv(os.path.join(X.RES, f"paper_{n}_runs.csv"))
    name = {3: "West Hollywood", 6: "Downtown", 7: "Playa del Rey", 8: "Mid-City", 9: "Hollywood", 10: "Pasadena"}
    d = rd("sites")
    b = d[d.config == "base"]
    L += ["## 1. Resilience under multiple hazards (fleet A, four existing depots)", "",
          "| Day | On time, % | Change, points | Drivers' delay, min/trip | Hours suspended |", "|---|---|---|---|---|"]
    o = b[b.scenario == "ordinary"].set_index("seed")
    for sc in X.SCEN_ORDER:
        x = b[b.scenario == sc].set_index("seed")
        df = (x.all_on_time_pct - o.all_on_time_pct).dropna()
        L.append(f"| {sc} | {x.all_on_time_pct.mean():.1f} | {df.mean():+.1f} ± {1.96 * df.std() / np.sqrt(len(df)):.1f} | {x.human_delay_per_trip.mean():.1f} | {x.suspended_h.mean():.1f} |")
    r = rd("resilience")
    L += ["", "| Event | Service lost in 72 h, hours | Lowest 3-h level, % | Back at 90% after, h |", "|---|---|---|---|"]
    rng = np.random.default_rng(0)
    for sc in R.SCENS:
        x = r[r.scenario == sc]
        ca, re_ = (x[[f"{z}_{k:02d}" for k in range(R.HOURS)]].to_numpy(float) for z in ("case", "ref"))
        lost, low, back = R.summarize(ca.sum(0), re_.sum(0))
        bs = [R.summarize(ca[i].sum(0), re_[i].sum(0))[0] for i in rng.integers(0, len(x), (1000, len(x)))]
        L.append(f"| {sc} | {lost:.1f} ({np.percentile(bs, 2.5):.1f}–{np.percentile(bs, 97.5):.1f}) | {100 * low:.0f} | {'> 72' if back >= R.HOURS else int(back)} |")
    p = rd("paths")
    L += ["", "| Event | Measure | No grid outage | Full model | C depot power | A slower roads | B stopped AVs |", "|---|---|---|---|---|---|---|"]
    for sc in ("med", "psps", "fire3", "quake"):
        for col, lab in (("all_on_time_pct", "on time, points"), ("human_delay_per_trip", "drivers' delay, min/trip")):
            f = p[p.scenario == sc].groupby("variant")[col].mean()
            val = lambda S_: f[f"P{int('P' in S_)}R{int('R' in S_)}A{int('A' in S_)}"]
            sh = {q: sum(factorial(len(c)) * factorial(2 - len(c)) / 6 * (val(set(c) | {q}) - val(set(c)))
                         for n in range(3) for c in combinations([z for z in "PRA" if z != q], n)) for q in "PRA"}
            L.append(f"| {sc} | {lab} | {val(set()):.2f} | {val(set('PRA')):.2f} | " + " | ".join(f"{sh[q]:+.2f}" for q in "PRA") + " |")
    L += ["", "## 2. Where to add a depot (fleet A)", "", "| Fifth depot | On time over a year, % | Change, points | Mean wait, min | Change, min | Drivers' delay, change in min/trip |", "|---|---|---|---|---|---|"]
    rows = []
    for c in d.config.unique():
        v, wt = annual(d[d.config == c], "all_on_time_pct", w)[0], annual(d[d.config == c], "all_rider_wait", w)[0]
        dd = [annual(paired(d, "config", c, "base", k), k, w) for k in ("all_on_time_pct", "all_rider_wait", "human_delay_per_trip")]
        rows.append((dd[0][0], f"| {name[int(c)] if c != 'base' else '(none)'} | {v:.2f} | {dd[0][0]:+.2f} ± {dd[0][1]:.2f} | {wt:.2f} | {dd[1][0]:+.2f} ± {dd[1][1]:.2f} | {dd[2][0]:+.3f} ± {dd[2][1]:.3f} |"))
    L += [x for _, x in sorted(rows, reverse=True)]
    path = os.path.join(X.RES, "paper_fleets_runs.csv")
    if os.path.exists(path):
        q = pd.read_csv(path)
        L += ["", "## 3. Depot sharing as fleets B and C enter", "", "Six depots in every row; + is better for on time.", "",
              "| Chargers | Fleets | Rule | " + " | ".join(f"{k}: on time, %" for k in COLS.values()) + " | " + " | ".join(f"{k}: vs own, points" for k in COLS.values()) + " |", "|" + "---|" * 11]
        for var in ("main", "lean"):
            e = q[q.variant == var]
            ww = w if var == "main" else None
            for stage, strat, _, _ in layouts():
                z, cells, diffs = e[e.config == f"{stage}:{strat}"], [], []
                for co in COLS:
                    col = f"{co}_on_time_pct"
                    if col not in z or z[col].isna().all():
                        cells.append("–"); diffs.append("–")
                        continue
                    dz = paired(e, "config", f"{stage}:{strat}", f"{stage}:own", col)
                    if ww:
                        cells.append(f"{annual(z, col, ww)[0]:.2f}")
                        a = annual(dz, col, ww)
                        diffs.append(f"{a[0]:+.2f} ± {a[1]:.2f}")
                    else:
                        cells.append(" / ".join(f"{z[z.scenario == s][col].mean():.1f}" for s in LEAN_SCEN))
                        diffs.append(" / ".join(f"{dz[dz.scenario == s][col].mean():+.1f}" for s in LEAN_SCEN))
                L.append(f"| {'30 per depot, yearly' if ww else '20 per depot: ordinary / storm / PSPS / earthquake'} | {stage} | {strat} | " + " | ".join(cells) + " | " + " | ".join(diffs) + " |")
    out = os.path.join(X.RES, "paper_scenarios.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "calibrate":
        calibrate([float(x) for x in sys.argv[2:]])
    elif what == "report":
        report()
    elif what == "resilience":
        resilience_run()
    elif what in ("sites", "paths", "fleets"):
        X.run("paper_" + what, {"sites": site_jobs, "paths": path_jobs, "fleets": fleet_jobs}[what]())
