"""
experiments.py -- run the depot-placement and multi-fleet experiments.

    python -m coupled.experiments placement     # base 4 depots + one candidate (Waymo only)
    python -m coupled.experiments fleets        # Waymo + Tesla: exclusive vs universal depots
    python -m coupled.experiments ra            # sensitivity: remote-assistance handling time
    python -m coupled.experiments ablation      # which route from the grid does the harm
    python -m coupled.experiments mapping       # sensitivity: which bus each node hangs on
    python -m coupled.experiments all

Every configuration sees the same seeds, so the same demand and the same hazard events
(common random numbers): differences between configurations come from the configuration.
Results: coupled/results/<experiment>_runs.csv (one row per simulated day).
"""
import csv
import os
import pickle
import subprocess
import sys
import threading
import time
from multiprocessing import Pool

import numpy as np

from . import config as C

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
SCEN_ORDER = ["ordinary", "rain", "line_fault", "planned", "med", "psps", "fire1", "fire3",
              "flood100", "flood500", "quake", "stall"]
BIG_GRID = ["med", "psps", "fire3", "flood500", "quake"]        # can darken >= 3 nodes
GRID_SCEN = ["line_fault", "planned", "med", "psps", "fire3", "flood100", "flood500", "quake"]
BASE = tuple(C.EXISTING_DEPOTS)

_W = {}


def _init(days=1):
    from grid_layer.feeder import Feeder
    from .scenarios import build_scenarios
    _W["feeder"] = Feeder()
    _W["scen"] = {1: build_scenarios(_W["feeder"])}
    if days > 1:
        _W["scen"][days] = build_scenarios(_W["feeder"], days)


def events_for(key, seed, days=1):
    from .scenarios import ordinary
    if key == "ordinary":
        return ordinary(None)
    rng = np.random.default_rng([seed, SCEN_ORDER.index(key)])
    return _W["scen"][days][key].make(rng)


def prepare(job):
    """Step 1 of a day: draw the hazard events and solve the grid. Step 2 (sim_worker) needs only the result."""
    from .grid_link import solve_grid
    days = job.get("days", 1)
    if "solved" in job:                     # grid states given directly (calibrate_ra.py)
        return dict(job, segments=job["solved"])
    if "DEPOT_RATED_MW" in job.get("config", {}):   # a depot of another size asks the grid for another load
        C.DEPOT_RATED_MW = job["config"]["DEPOT_RATED_MW"]
    feeder = _feeder(job.get("node_bus"))   # first: the wildfire scenario looks up Hollywood's bus
    ev = job.get("events") or events_for(job["scenario"], job["seed"], days)
    seg = solve_grid(feeder, set(job["built"]), ev["grid"], 1440 * days).segments
    if job.get("depots_always_on"):                      # ablation: the outage reaches the signals but not the depots
        full = {n: (C.DEPOT_RATED_MW if n in job["built"] else 0.0) for n in C.NODE_BUS}
        seg = [(t, dark, full) for t, dark, _ in seg]
    return dict(job, events=dict(ev, grid=[]), segments=seg)


def _feeder(node_bus):
    """The feeder with the depots attached to the buses of this node -> bus table (default: config.NODE_BUS)."""
    if not node_bus:
        return _W["feeder"]
    from grid_layer.feeder import Feeder
    if _W.get("map") != node_bus:
        C.NODE_BUS.clear()
        C.NODE_BUS.update(node_bus)
        for n, b in node_bus.items():
            C.GP.DEPOTS[f"N{n}"]["bus"] = b
        _W["map"], _W["mapped"] = node_bus, Feeder()
    return _W["mapped"]


def _feed(jobs, results, post):
    """One worker process. CAV_SIM_PYTHON picks the interpreter (PyPy is 2-3x faster, same numbers)."""
    env = dict(os.environ, PYTHONPATH=C.ROOT)
    w = subprocess.Popen([os.environ.get("CAV_SIM_PYTHON", sys.executable), "-m", "coupled.sim_worker"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, cwd=C.ROOT)
    while True:
        try:
            i, job = next(jobs)
        except StopIteration:
            break
        pickle.dump((i, job), w.stdin, protocol=4)
        w.stdin.flush()
        i, m = pickle.load(w.stdout)
        results.append((i, post(job, m) if post else m))
    w.stdin.close()
    w.wait()


class _Kept(list):
    """List of (job number, result) that also appends every new item to a file."""

    def __init__(self, path):
        super().__init__()
        self.path, self.lock = path, threading.Lock()
        if path and os.path.exists(path):
            with open(path, "rb") as f:
                while True:
                    try:
                        list.append(self, pickle.load(f))
                    except (EOFError, pickle.UnpicklingError):
                        break

    def append(self, x):
        with self.lock:
            super().append(x)
            if self.path:
                with open(self.path, "ab") as f:
                    pickle.dump(x, f)


class _Locked:
    def __init__(self, it):
        self.it, self.lock = it, threading.Lock()

    def __next__(self):
        with self.lock:
            return next(self.it)


def run_days(jobs, procs=2, name="", days=1, post=None, save=None):
    """Metrics of every job, in order. A job: seed, scenario (or events), built, fleets, access and optionally days,
    signals, config (values of config.py to change), by_hour, trips, hourly. post(job, metrics) is applied to each result. save: a file that keeps finished results, so an interrupted run resumes."""
    t0, res = time.time(), _Kept(save)
    had = {i for i, _ in res}
    order = sorted((i for i in range(len(jobs)) if i not in had), key=lambda i: (str(jobs[i].get("node_bus", "")), jobs[i].get("scenario", ""), jobs[i]["seed"], str(jobs[i]["built"])))
    with Pool(procs, initializer=_init, initargs=(days,)) as pool:
        ready = _Locked(zip(order, pool.imap(prepare, [jobs[i] for i in order], chunksize=8)))
        th = [threading.Thread(target=_feed, args=(ready, res, post)) for k in range(procs)]
        for x in th:
            x.start()
        while any(x.is_alive() for x in th):
            time.sleep(5)
            if len(res) // 500 != _W.get("seen", 0):
                _W["seen"] = len(res) // 500
                print(f"  {name}: {len(res)}/{len(jobs)} days, {time.time() - t0:.0f} s", flush=True)
    if len(res) != len(jobs):
        raise RuntimeError(f"{len(jobs) - len(res)} days failed")
    res = dict(res)
    print(f"{name}: {len(jobs)} runs in {time.time() - t0:.0f} s", flush=True)
    return [res[i] for i in range(len(jobs))]


def to_row(job, m):
    row = {k: job[k] for k in ("experiment", "config_name", "variant", "scenario", "seed")}
    row["config"] = row.pop("config_name")
    row.update(job.get("tags", {}))
    row.update({k: round(v, 4) if isinstance(v, float) else v for k, v in m.items() if not k.startswith("_")})
    return row


def job(experiment, config_name, variant, scen, seed, built, fleets=None, access=None, tags=None, **kw):
    fleets = fleets or [C.WAYMO]
    return dict(experiment=experiment, config_name=config_name, variant=variant, scenario=scen, seed=seed, built=tuple(built),
                fleets=fleets, access=access or {f["name"]: tuple(built) for f in fleets}, tags=tags or {}, **kw)


def placement_jobs(n_ord=200, n_scen=100):
    jobs = []
    cfgs = [("base", BASE)] + [(f"+{c}", BASE + (c,)) for c in C.CANDIDATE_SITES]
    for name, built in cfgs:
        for scen in SCEN_ORDER:
            for s in range(n_ord if scen == "ordinary" else n_scen):
                jobs.append(job("placement", name, "main", scen, s, built, tags=dict(new_site=name[1:] if name != "base" else ""),
                                trips=True))
    for scen in GRID_SCEN:                                  # base layout: what the grid does through each route
        for s in range(n_scen):
            for var, kw in (("signals_off", dict(signals=False)),        # dark signals neither slow roads nor stop AVs
                            ("no_stops", dict(config=dict(RA_ON=False))),  # AVs cross dark signals without asking
                            ("art0.2", dict(config=dict(SIGNAL_FACTOR={"art": 0.2, "fwy": 0.80}))),
                            ("art0.3", dict(config=dict(SIGNAL_FACTOR={"art": 0.3, "fwy": 0.825})))):
                jobs.append(job("placement", "base", var, scen, s, BASE, tags=dict(new_site=""), trips=True, **kw))
    return jobs


def ra_jobs(n_scen=50):
    """How much do the remote-assistance assumptions matter? Handling time x0.5 and x2, and no stops at all."""
    jobs = []
    for f in (0.0, 0.5, 1.0, 2.0):
        cfg = dict(RA_ON=False) if f == 0 else dict(RA_HANDLE_MIN=C.RA_HANDLE_MIN * f)
        for name, built in (("base", BASE), ("+6", BASE + (6,)), ("+9", BASE + (9,))):
            for scen in ("med", "psps", "fire3", "quake"):
                for s in range(n_scen):
                    jobs.append(job("ra", name, f"x{f:g}", scen, s, built, config=cfg))
    return jobs


def ablation_jobs(n_scen=100):
    """Which of the grid's three routes does the harm? All 8 on/off combinations of
    P  depots lose power | R  dark signals cut road capacity | A  AVs stop at dark signals for remote assistance."""
    jobs = []
    for P in (0, 1):
        for R in (0, 1):
            for A in (0, 1):
                cfg = dict(RA_ON=bool(A))
                if not R:
                    cfg["SIGNAL_FACTOR"] = {"art": 1.0, "fwy": 1.0}
                for scen in ("med", "psps", "fire3", "quake"):
                    for s in range(n_scen):
                        jobs.append(job("ablation", "base", f"P{P}R{R}A{A}", scen, s, BASE, config=cfg, trips=True,
                                        depots_always_on=not P))
    return jobs + [job("ablation", "base", "main", "ordinary", s, BASE, trips=True) for s in range(n_scen)]


def mapping_jobs(n_scen=15, k=6):
    """Does the answer depend on which feeder bus each node hangs on? 6 random mappings that keep the hazard zones."""
    from .feeder_sensitivity import random_maps
    jobs = []
    for name, m in random_maps(k).items():
        for cfg, built in [("base", BASE)] + [(f"+{c}", BASE + (c,)) for c in C.CANDIDATE_SITES]:
            for scen in GRID_SCEN:
                for s in range(n_scen):
                    jobs.append(job("mapping", cfg, "main", scen, s, built, node_bus=m, tags=dict(map=name)))
    return jobs


def fleet_jobs(n_ord=40, n_scen=20, scen=("line_fault", "med", "psps", "quake")):
    jobs = []
    for nt in C.TESLA_SIZES:
        tesla = dict(name="Tesla", n_av=nt, requests_per_day=round(C.WAYMO["requests_per_day"] * nt / C.WAYMO["n_av"]))
        fleets = [C.WAYMO, tesla]
        cfgs = [("shared_existing", "universal", "", BASE, {"Waymo": BASE, "Tesla": BASE})]
        for c in C.CANDIDATE_SITES:
            allb = BASE + (c,)
            cfgs.append((f"exclusive+{c}", "exclusive", str(c), allb, {"Waymo": BASE, "Tesla": (c,)}))
            cfgs.append((f"universal+{c}", "universal", str(c), allb, {"Waymo": allb, "Tesla": allb}))
        for name, mode, site, built, acc in cfgs:
            for sc in ("ordinary",) + tuple(scen):
                for s in range(n_ord if sc == "ordinary" else n_scen):
                    jobs.append(job("fleets", f"T{nt}:{name}", "main", sc, s, built, fleets, acc,
                                    dict(tesla_n=nt, mode=mode, new_site=site)))
    return jobs


def write_csv(path, rows):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval="", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["config"], r["variant"], r["scenario"], r["seed"])))


def run(name, jobs):
    """Runs the jobs and writes results/<name>_runs.csv. Jobs with trips=True also get the traffic metric: every day is
    compared, trip by trip, with the ordinary weekday of the same seed and the existing 4 depots, which run first."""
    from .traffic_metric import columns
    os.makedirs(RES, exist_ok=True)
    first = [j for j in jobs if j.get("trips") and (j["config_name"], j["variant"], j["scenario"]) == ("base", "main", "ordinary")]
    rest = [j for j in jobs if not any(j is x for x in first)] if first else jobs
    base = {}

    def keep(j, m):
        base[j["seed"]] = m["_trips"]
        return m
    ms = run_days(first, name=name + " (baseline)", post=keep) if first else []

    def compare(j, m):
        if "_trips" in m:
            m.update(columns(m.pop("_trips"), base[j["seed"]]))
        return m
    ms = [compare(j, m) for j, m in zip(first, ms)] + run_days(rest, name=name, post=compare, save=os.environ.get("CAV_SAVE"))
    rows = [to_row(j, m) for j, m in zip(first + rest, ms)]
    write_csv(os.path.join(RES, f"{name}_runs.csv"), rows)
    return rows


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    for key, make in (("placement", placement_jobs), ("fleets", fleet_jobs), ("ra", ra_jobs), ("ablation", ablation_jobs),
                      ("mapping", mapping_jobs)):
        if what in (key, "all"):
            run(key, make())
