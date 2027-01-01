"""
paper_checks.py -- the runs of the paper that paper_scenarios.py does not make: recovery, traffic incidents, robustness.

Same vehicle scale and depots as paper_scenarios.py. Each name writes results/paper_<name>_runs.csv:

  recovery   Fig. 3, Table 3   four days with and without each event; extra delay of human drivers by hour after the event
  incidents  Section 3.1       200 ordinary days, each kind of traffic incident switched off in turn
  storms     Table 5           the same 60 storms with other help rates, agent times, batteries, and no suspension of service
  sharing    Section 3.3       fixed total demand; a seventh depot for fleet B at Mid-City instead of sharing
  demand     Section 3.2       the six sites when Downtown and LAX draw three times as many trips
  cap        Section 4         travel time capped at 12 instead of 6 times free flow
  bigdepot   Section 4         depots three times as large on the feeder, with and without loss of depot power
  fine       Section 3.3       1 model AV = 5 real ones instead of 10

    python -m coupled.paper_checks all | recovery | incidents | storms | sharing | demand | cap | bigdepot | fine
    python -m coupled.paper_checks verify        # reruns a few days of every file and compares them with the files
"""
import os
import sys

import numpy as np
import pandas as pd

from . import config as C
from . import experiments as X
from . import paper_scenarios as K
from . import resilience as R

A = [K.fleet("A")]
H = K.CFG["RA_HANDLE_MIN"]
P = C.RA_REQUEST_P
NO_SLOW = dict(SIGNAL_FACTOR={"art": 1.0, "fwy": 1.0})       # path A off: dark signals do not slow roads
NO_STOP = dict(RA_ON=False)                                  # path B off: AVs cross dark signals without asking
KEEP = ["human_trips", "human_delay_per_trip", "all_on_time_pct", "Waymo_on_time_pct", "B_on_time_pct", "C_on_time_pct",
        "all_requests", "ra_requests", "ra_long_stops", "suspended_h"]
INCIDENTS = {"none": "", "lane": "1", "closure": "2", "major": "3", "human": "123", "av": "456", "all": "123456"}


def cfg(**k):
    return {**K.CFG, **k}


def job(name, config, variant, sc, s, built=X.BASE, fleets=None, access=None, c=None, **kw):
    return X.job("paper_" + name, config, variant, sc, s, built, fleets or A, access, config=c or K.CFG, **kw)


# ------------------------------------------------------------------ the jobs
def incident_jobs(n=200):
    return [job("incidents", "base", v, "ordinary", s, c=cfg(INCIDENTS_OFF=o)) for s in range(n) for v, o in INCIDENTS.items()]


STORMS = {"main": {}, "help 11.5%, 8.2 min": dict(RA_REQUEST_P=P / 2, RA_HANDLE_MIN=2 * H),
          "help 46%, 2.05 min": dict(RA_REQUEST_P=2 * P, RA_HANDLE_MIN=H / 2),
          "help 11.5%, 4.1 min": dict(RA_REQUEST_P=P / 2), "help 46%, 4.1 min": dict(RA_REQUEST_P=2 * P),
          "never suspended": dict(RA_SUSPEND_AFTER_MIN=10 ** 9)}
STORMS_TOTAL = {"no battery": dict(SIGNAL_BACKUP_SHARE=0.0), "all battery": dict(SIGNAL_BACKUP_SHARE=1.0),
                "agent time halved": dict(RA_HANDLE_MIN=H / 2), "agent time doubled": dict(RA_HANDLE_MIN=2 * H)}


def storm_jobs(n=60):
    """config: the assumption. variant: A1/A0 dark signals slow roads or not, B1/B0 AVs stop or not. Without stops ("any") the
    assumptions about remote assistance do not matter."""
    out = []
    for s in range(n):
        out += [job("storms", "any", "A0B0", "med", s, c=cfg(**NO_STOP, **NO_SLOW)), job("storms", "any", "A1B0", "med", s, c=cfg(**NO_STOP))]
        for k, v in STORMS.items():
            out += [job("storms", k, "A0B1", "med", s, c=cfg(**v, **NO_SLOW)), job("storms", k, "A1B1", "med", s, c=cfg(**v))]
        out += [job("storms", k, "A1B1", "med", s, c=cfg(**v)) for k, v in STORMS_TOTAL.items()]
    return out


def sharing_jobs(n=40):
    out, total = [], K.fleet("A")["requests_per_day"]
    for stage, rule, built, acc in K.layouts():
        fl = [K.fleet(k) for k in stage.split("+")]
        n_av = sum(f["n_av"] for f in fl)
        fixed = [dict(f, requests_per_day=round(total * f["n_av"] / n_av)) for f in fl]
        out += [job("sharing", f"{stage}:{rule}", "fixed demand", "ordinary", s, built, fixed, {K.CODE[k]: v for k, v in acc.items()}) for s in range(n)]
        if rule == "own":
            more = {**acc, "B": tuple(acc["B"]) + (8,)}
            out += [job("sharing", f"{stage}:own, 7th depot", "own demand", "ordinary", s, built + (8,), fl,
                        {K.CODE[k]: v for k, v in more.items()}) for s in range(n)]
    return out


def demand_jobs(n=40):
    c = cfg(NODE_WEIGHTS={6: 3.0, 4: 3.0})
    return [job("demand", f"+{x}" if x else "base", "Downtown and LAX x3", "ordinary", s, X.BASE + ((x,) if x else ()), c=c)
            for x in (0,) + tuple(C.CANDIDATE_SITES) for s in range(n)]


def cap_jobs(n=20):
    return [job("cap", "base", f"cap {m}", sc, s, c=cfg(MAX_TTI=float(m))) for m in (6, 12) for sc in ("ordinary", "quake", "med") for s in range(n)]


def bigdepot_jobs(n=40):
    mw = 3 * C.DEPOT_RATED_MW
    c = cfg(DEPOT_RATED_MW=mw, PORT_MW=mw / K.PORTS)
    return [job("bigdepot", "base", v, sc, s, c=c, depots_always_on=on) for v, on in (("grid", False), ("always on", True))
            for sc in ("ordinary", "med") for s in range(n)]


def fine_jobs(n=20):
    real = 5
    fl = lambda k: dict(name=K.CODE[k], n_av=C.REAL_FLEETS[k] // real, requests_per_day=round(C.REQUESTS_PER_AV_DAY * C.REAL_FLEETS[k] / real))
    c = cfg(VEHICLE_SCALE=60 // real, PORTS_PER_DEPOT=C.REAL_CHARGERS_PER_DEPOT // real, PORT_MW=C.DEPOT_RATED_MW * real / C.REAL_CHARGERS_PER_DEPOT)
    out = [job("fine", f"{st}:{r}", "1:5", "ordinary", s, b, [fl(k) for k in st.split("+")], {K.CODE[k]: v for k, v in a.items()}, c)
           for st, r, b, a in K.layouts() if st == "A+B+C" for s in range(n)]
    return out + [job("fine", "base", "1:5", "ordinary", s, X.BASE, [fl("A")], c=c) for s in range(n)]


JOBS = dict(incidents=incident_jobs, storms=storm_jobs, sharing=sharing_jobs, demand=demand_jobs, cap=cap_jobs, bigdepot=bigdepot_jobs, fine=fine_jobs)


# ------------------------------------------------------------------ running them
def path(name):
    return os.path.join(X.RES, f"paper_{name}_runs.csv")


def rows(jobs, results):
    return pd.DataFrame([dict(config=j["config_name"], variant=j["variant"], scenario=j["scenario"], seed=j["seed"],
                              **{k: round(m[k], 4) for k in KEEP if m.get(k) is not None}) for j, m in zip(jobs, results)])


def run(name):
    js = JOBS[name]()
    d = rows(js, X.run_days(js, name=name))
    d.sort_values(["config", "variant", "scenario", "seed"]).to_csv(path(name), index=False, lineterminator="\n")


def recovery_rows(seeds):
    """Four weekdays with each event against the same four without it, trip by trip. By hour after the start of the event:
    ex = extra delay, ref = delay without the event (trips that finish in both), lost = trips that do not finish, n = all trips."""
    X._init(R.DAYS)
    start = {(sc, s): R.onset_h(X.events_for(sc, s, R.DAYS)) for sc in R.SCENS for s in seeds}
    base = {}

    def keep(j, m):
        base[j["seed"]] = m.pop("_trips")
        return m

    def compare(j, m):
        case, ref, a = m.pop("_trips"), base[j["seed"]], start[j["scenario"], j["seed"]]
        z = {k: np.zeros(R.HOURS) for k in ("ex", "ref", "lost", "n")}
        for vid, (t, d) in ref.items():
            h = int(t) // 60 - a
            if 0 <= h < R.HOURS:
                z["n"][h] += 1
                if case.get(vid) is None:
                    z["lost"][h] += 1
                else:
                    z["ex"][h] += case[vid][1] - d
                    z["ref"][h] += d
        m["_cols"] = {f"{k}_{h:02d}": round(float(v[h]), 3) for k, v in z.items() for h in range(R.HOURS)}
        return m
    js = [job("recovery", "base", "main", "ordinary", s, days=R.DAYS, trips=True) for s in seeds]
    X.run_days(js, name="recovery (without the events)", days=R.DAYS, post=keep)
    js = [job("recovery", "base", "main", sc, s, days=R.DAYS, trips=True) for sc in R.SCENS for s in seeds]
    res = X.run_days(js, name="recovery", days=R.DAYS, post=compare)
    return pd.DataFrame([dict(scenario=j["scenario"], seed=j["seed"], onset_h=start[j["scenario"], j["seed"]], **m["_cols"]) for j, m in zip(js, res)])


def recovery(n=30):
    recovery_rows(range(n)).to_csv(path("recovery"), index=False, lineterminator="\n")


# ------------------------------------------------------------------ a quick check that this computer gives the same numbers
def verify():
    """Seed 3 of every group of every file, about 180 days. Exact match expected: every random draw comes from the seed."""
    bad, seed = 0, 3

    def compare(name, d, keys, cols):
        nonlocal bad
        old = pd.read_csv(path(name)).set_index(keys).sort_index()
        new = d.set_index(keys).sort_index()
        cols = [c for c in cols if c in new and c in old]
        gap = float(np.nanmax(np.abs(new[cols].to_numpy(float) - old.loc[new.index, cols].to_numpy(float))))
        bad += gap > 1e-3
        print(f"{'same     ' if gap <= 1e-3 else 'DIFFERENT'}  paper_{name}_runs.csv: {len(new)} days, largest difference {gap:.2g}", flush=True)
    for name, f in dict(sites=K.site_jobs, paths=K.path_jobs, fleets=K.fleet_jobs, **JOBS).items():
        js = [j for j in f() if j["seed"] == seed]
        for j in js:
            j.pop("trips", None)
        compare(name, rows(js, X.run_days(js, name=name)), ["config", "variant", "scenario", "seed"], ["human_delay_per_trip", "all_on_time_pct"])
    d = recovery_rows([seed])
    compare("recovery", d, ["scenario", "seed"], [c for c in d if c[:2] in ("ex", "re")])
    print("All files reproduced." if not bad else f"{bad} file(s) differ.")
    return bad


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "verify":
        sys.exit(1 if verify() else 0)
    names = ["recovery", *JOBS] if what == "all" else [what]
    if not set(names) <= {"recovery", *JOBS}:
        sys.exit(__doc__)
    for nm in names:
        recovery() if nm == "recovery" else run(nm)
