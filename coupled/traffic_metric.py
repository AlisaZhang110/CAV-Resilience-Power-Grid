"""
traffic_metric.py -- the traffic metric: % change in congestion delay from baseline traffic.

BASELINE TRAFFIC = an ordinary weekday (recurring congestion + everyday incidents) with the existing 4 depots.
Every case (a 5th depot, a hazard day, or both) is compared with the baseline day that has the same seed, so the
two days have the same human trips. 0 % = baseline, +50 % = half again as much delay, negative = improvement.

    % change = 100 x (delay in the case - baseline delay) / baseline delay          (vehicle-minutes, summed over days)

What the "Cost of congestion" slide supplies (TTI Urban Mobility Report; config.DELAY_SHARE_BY_HOUR):
  * Baseline by hour: B_h = w_h x the day's baseline delay, w_h = share of LA's real delay in hour h. The change in
    an hour is 100 x extra_h / B_h. Dividing by the model's own delay in that hour would blow up: the model has
    almost no delay after 20:00. Hours the slide puts at 0 (00-05) have no %.
  * Size: 1 % of baseline = config.LA_DELAY_HOURS_PER_YR x MODEL_SHARE_OF_LA_DELAY / 100 person-hours a year.

Matched trips. Only trips that finish in BOTH days are compared. Without this a hazard that cuts a node off looks
like an improvement: its worst trips never finish and drop out of the average. The share of baseline trips that do
not finish is reported next to the %.

Annual value: sum_s rate_s x days_s / 365 x (% change on a scenario-s day), the weighting report.py uses. One
baseline for everything means the terms add up. A layout's traffic improvement is its annual value minus the
existing-4 annual value, in % of baseline traffic.

Settings are those of the Dec 2026 deck: 2.0 mi/kWh, 35-min sessions, Hollywood outside the PSPS zone (but dark on
3-road wildfire days), dark-signal stall at exactly P = 0.5 (average of a run with and a run without it).

    python -m coupled.traffic_metric run       # ~3,050 simulated days, ~30 min on 2 cores; resumes if stopped
    python -m coupled.traffic_metric report    # tables -> results/traffic_pct_*.csv, figure -> figures/fig19
"""
import csv
import os
import sys
import time
from heapq import heappop, heappush
from itertools import count
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import config as C
from . import feeder_sensitivity as FS

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
OUT = os.path.join(RES, "traffic_pct_runs.csv")
HOURS = range(24)
W = np.array(C.DELAY_SHARE_BY_HOUR, dtype=float)
W = W / W.sum()
N_BOOT = 2000

_W = {}


# ============================================================ the metric
def matched_hours(case, base):
    """case, base: {trip id: (departure minute, delay)} of two days with the same seed.
    Returns (extra delay by hour, baseline delay by hour, trips matched, baseline trips not finished in the case)."""
    extra, ref, n = np.zeros(24), np.zeros(24), 0
    for vid, (t0, d0) in base.items():
        x = case.get(vid)
        if x is None:
            continue
        h = int(t0) // 60
        extra[h] += x[1] - d0
        ref[h] += d0
        n += 1
    return extra, ref, n, len(base) - n


def pct_change(extra, ref):
    """extra, ref: delay by hour, shape (..., 24), already summed over days. Returns % change from baseline."""
    return 100.0 * np.asarray(extra, float).sum(axis=-1) / np.asarray(ref, float).sum(axis=-1)


def pct_change_by_hour(extra, ref):
    """Same, hour by hour, against the slide's baseline for that hour (NaN where the slide has no delay)."""
    b = W * np.asarray(ref, float).sum(axis=-1, keepdims=True)
    return 100.0 * np.divide(extra, b, out=np.full(np.shape(b), np.nan), where=b > 0)


def hours_per_year(pct):
    """% of baseline traffic -> person-hours of delay a year in the model region."""
    return pct / 100.0 * C.LA_DELAY_HOURS_PER_YR * C.MODEL_SHARE_OF_LA_DELAY


# ============================================================ runs
def _fast_routes(self):
    """Same result as v3's Sim.routes() (same Dijkstra, same tie-breaking as networkx), without the graph overhead."""
    if self._route_t == self.t:
        return self._dist, self._paths
    from av_traffic_sim_tod import EDGES, NODES, ekey
    adj = {n: [] for n in NODES}
    for u, v, _ in EDGES:
        if ekey(u, v) not in self.blocked:
            adj[u].append((v, self.travel_time(u, v)))
            adj[v].append((u, self.travel_time(v, u)))
    self._dist, self._paths = {}, {}
    for s in NODES:
        dist, seen, paths, c = {}, {s: 0}, {s: [s]}, count()
        fringe = [(0, next(c), s)]
        while fringe:
            d, _, v = heappop(fringe)
            if v in dist:
                continue
            dist[v] = d
            for u, w in adj[v]:
                if u not in dist and (u not in seen or d + w < seen[u]):
                    seen[u] = d + w
                    heappush(fringe, (d + w, next(c), u))
                    paths[u] = paths[v] + [u]
        self._dist[s], self._paths[s] = dist, paths
    self._route_t = self.t
    return self._dist, self._paths


def _init():
    FS._init()
    from .sim import CoupledSim
    CoupledSim.routes = _fast_routes
    _W["maps"] = {"deck": FS.targeted()["hwd_nowui"], "fire3": FS.M0}


def _day(built, scen, seed, stall):
    from .scenarios import ordinary
    from .sim import CoupledSim
    m = "fire3" if scen == "fire3" else "deck"       # LADWP cut power in the Jan 2025 fire areas, but runs no PSPS
    feeder = FS._feeder(m, _W["maps"][m])
    ev = ordinary(None) if scen == "ordinary" else \
        FS._W["scen"][scen].make(np.random.default_rng([seed, FS.SCEN_ORDER.index(scen)]))
    C.STALL_ON_DARK_SIGNALS, C.STALL_P_GIVEN_DARK = stall, 1.0
    return CoupledSim(seed, [C.WAYMO], {"Waymo": built}, set(built), ev, feeder, profiles=FS._W["prof"]).run()


def run_job(job):
    """All 7 layouts on one (scenario, seed) day, each compared with that seed's baseline day."""
    scen, seed = job
    if _W.get("seed") != seed:
        _W["seed"], _W["base"] = seed, _day(FS.BASE, "ordinary", seed, False).human_trip_delay
    rows = []
    for cfg, built in FS.CFGS:
        sims = [("on", _day(built, scen, seed, True))]
        if sims[0][1].stall_log and scen != "stall":       # the trigger fired: also run the day without it
            sims.append(("off", _day(built, scen, seed, False)))
        for trig, s in sims:
            extra, ref, n, lost = matched_hours(s.human_trip_delay, _W["base"])
            row = dict(config=cfg, scenario=scen, seed=seed, stall=trig if len(sims) == 2 else "none",
                       trips_matched=n, trips_unfinished=lost, all_rider_wait=round(s.metrics()["all_rider_wait"], 4))
            row.update({f"extra_{h:02d}": round(float(extra[h]), 3) for h in HOURS})
            row.update({f"base_{h:02d}": round(float(ref[h]), 3) for h in HOURS})
            rows.append(row)
    return rows


def run(procs=2):
    os.makedirs(RES, exist_ok=True)
    jobs = [(sc, s) for s in range(FS.N_ORD) for sc in FS.SCEN_ORDER if sc == "ordinary" or s < FS.N_SCEN]
    done = set()
    if os.path.exists(OUT):
        done = {(r["scenario"], int(r["seed"])) for r in csv.DictReader(open(OUT))}
    jobs = [j for j in jobs if j not in done]
    print(f"{len(jobs)} scenario-days x 7 layouts to run", flush=True)
    t0, new = time.time(), not os.path.exists(OUT)
    with open(OUT, "a", newline="") as f, Pool(procs, initializer=_init) as pool:
        w = None
        for i, rows in enumerate(pool.imap_unordered(run_job, jobs, chunksize=6)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(rows[0]))
                if new:
                    w.writeheader()
            w.writerows(rows)
            f.flush()
            if (i + 1) % 20 == 0:
                print(f"  {i + 1}/{len(jobs)}, {time.time() - t0:.0f} s", flush=True)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


# ============================================================ analysis
def _arrays(df):
    """{(config, scenario): (extra[day, 24], base[day, 24])}, days in seed order, stall on / off averaged 50:50."""
    ex, ba = [f"extra_{h:02d}" for h in HOURS], [f"base_{h:02d}" for h in HOURS]
    g = df.groupby(["config", "scenario", "seed"])[ex + ba].mean().sort_index()
    return {k: (v[ex].to_numpy(), v[ba].to_numpy()) for k, v in g.groupby(level=["config", "scenario"])}


def tables(df, rates, seed=2026):
    arr = _arrays(df)
    scens = [s for s in FS.SCEN_ORDER if s != "ordinary"]
    w = {s: rates[s][0] * rates[s][1] / 365.0 for s in scens}
    w["ordinary"] = 1.0 - sum(w.values())
    cfgs = [c for c, _ in FS.CFGS]
    rng = np.random.default_rng(seed)
    point, boot = {}, {}
    for s in w:                                             # same resampled days for every layout (paired)
        n = len(arr[("base", s)][0])
        idx = rng.integers(n, size=(N_BOOT, n))
        for c in cfgs:
            e, b = arr[(c, s)]
            point[c, s] = pct_change(e.sum(0), b.sum(0))
            boot[c, s] = pct_change(e[idx].sum(1), b[idx].sum(1))
    lost = df.assign(p=100 * df.trips_unfinished / (df.trips_unfinished + df.trips_matched)) \
             .groupby(["config", "scenario"]).p.mean()
    ci = lambda x: np.percentile(x, [2.5, 97.5])
    rows = []
    for s in w:
        for c in cfgs:
            lo, hi = ci(boot[c, s])
            glo, ghi = ci(boot[c, s] - boot["base", s])
            rows.append(dict(scenario=s, config=c, days=len(arr[(c, s)][0]), pct_vs_baseline=point[c, s], lo=lo, hi=hi,
                             layout_effect=point[c, s] - point["base", s], layout_lo=glo, layout_hi=ghi,
                             unfinished_trips_pct=lost[c, s]))
    ann = []
    for c in cfgs:
        a = sum(w[s] * point[c, s] for s in w)
        d = a - sum(w[s] * point["base", s] for s in w)
        bd = sum(w[s] * (boot[c, s] - boot["base", s]) for s in w)
        lo, hi = ci(bd)
        ann.append(dict(config=c, site="(none)" if c == "base" else _names()[int(c[1:])], annual_pct_vs_baseline=a,
                        layout_effect_pct=d, lo=lo, hi=hi, layout_effect_hours_per_yr=hours_per_year(d)))
    ref = arr[("base", "ordinary")][1].sum(0)
    hourly = pd.DataFrame(dict(hour=list(HOURS), slide_share_pct=100 * W, model_share_pct=100 * ref / ref.sum()))
    for s in scens:                                         # existing 4 depots, change in each hour
        e, b = arr[("base", s)]
        hourly[f"pct_{s}"] = pct_change_by_hour(e.sum(0), b.sum(0))
    return pd.DataFrame(rows), pd.DataFrame(ann), hourly


def _names():
    from .report import NAMES
    return NAMES


def fig_traffic(cond, ann, path):
    from .report import plt, _vgrid, _note, SCEN_LABEL, BLUE, ORANGE, INK, INK2
    plt.rcParams.update({"font.size": 14})                  # sized for a slide
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.4), gridspec_kw=dict(wspace=0.5, width_ratios=[1.2, 1]))
    ax = axes[0]
    d = cond[(cond.config == "base") & (cond.scenario != "ordinary")].sort_values("pct_vs_baseline", ascending=False)
    y = np.arange(len(d))
    ax.barh(y, d.pct_vs_baseline, height=0.6, color=ORANGE,
            xerr=[d.pct_vs_baseline - d.lo, d.hi - d.pct_vs_baseline], error_kw=dict(ecolor=INK2, lw=1, capsize=3))
    right = d.hi.max()
    for yi, (_, r) in zip(y, d.iterrows()):
        t = f"{r.pct_vs_baseline:+.0f}%" if abs(r.pct_vs_baseline) >= 10 else f"{r.pct_vs_baseline:+.1f}%"
        if r.unfinished_trips_pct >= 1:
            t += f"  ({r.unfinished_trips_pct:.0f}% can't finish)"
        ax.text(max(r.hi, 0) + 0.015 * right, yi, t, va="center", fontsize=12, color=INK)
    ax.set_yticks(y, [SCEN_LABEL[s] for s in d.scenario])
    ax.invert_yaxis()
    ax.axvline(0, color=INK2, lw=1)
    ax.set_xlim(min(d.lo.min(), 0) * 1.1, right * 1.6)
    ax.set_xlabel("change in delay that day (% of baseline)")
    ax.set_title("Hazard days, existing 4 depots", fontsize=15)
    _vgrid(ax)
    ax = axes[1]
    a = ann[ann.config != "base"].sort_values("layout_effect_pct")
    y = np.arange(len(a))
    ax.errorbar(a.layout_effect_pct, y, xerr=[a.layout_effect_pct - a.lo, a.hi - a.layout_effect_pct], fmt="o",
                color=BLUE, ms=6, lw=1.4, capsize=3)
    for yi, v in zip(y, a.layout_effect_pct):
        ax.text(v, yi - 0.2, f"{v:+.2f}%", ha="center", va="bottom", fontsize=12, color=INK,
                bbox=dict(fc="#fcfcfb", ec="none", pad=1))
    ax.set_yticks(y, [f"+{s}" for s in a.site])
    ax.set_ylim(len(a) - 0.5, -0.7)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_xlabel("change in yearly delay (% of baseline)\nleft of 0 = less traffic")
    ax.set_title("Adding a 5th depot, whole year", fontsize=15)
    _vgrid(ax)
    fig.suptitle("Traffic: % change from baseline", x=0.01, ha="left", fontsize=18, fontweight="bold", y=1.02)
    _note(fig, "Baseline = ordinary weekday, existing 4 depots, same seeds. Human-driver delay, trips that finish on both days (can't finish = left out).\n"
          "Whiskers: 95% CI, bootstrap over days "
          f"({int(cond[cond.scenario == 'ordinary'].days.max())} ordinary, "
          f"{int(cond[cond.scenario != 'ordinary'].days.max())} per hazard). The two panels have different scales.", y=-0.12)
    fig.texts[-1].set_fontsize(11)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)
    plt.rcParams.update({"font.size": 10})


def report():
    from .report import _rates
    df = pd.read_csv(OUT)
    cond, ann, hourly = tables(df, _rates())
    cond.to_csv(os.path.join(RES, "traffic_pct_by_scenario.csv"), index=False)
    ann.to_csv(os.path.join(RES, "traffic_pct_annual.csv"), index=False)
    hourly.to_csv(os.path.join(RES, "traffic_pct_by_hour.csv"), index=False)
    fig_traffic(cond, ann, os.path.join(FIG, "fig19_traffic_pct_change.png"))
    return cond, ann


def markdown(cond, ann):
    from .report import md_table, SCEN_LABEL
    b = cond[(cond.config == "base") & (cond.scenario != "ordinary")].sort_values("pct_vs_baseline", ascending=False)
    b = b.assign(label=b.scenario.map(SCEN_LABEL))
    a = ann[ann.config != "base"].sort_values("layout_effect_pct")
    a = a.assign(khours=a.layout_effect_hours_per_yr / 1000)
    f = {k: "{:+.1f}" for k in ("pct_vs_baseline", "lo", "hi")} | {"unfinished_trips_pct": "{:.1f}"}
    g = {k: "{:+.2f}" for k in ("layout_effect_pct", "lo", "hi")} | {"khours": "{:+,.0f}"}
    return ("\n## Traffic: % change in congestion delay from baseline (definition: `traffic_metric.py`)\n\n"
            "Baseline = ordinary weekday, existing 4 depots. Settings of the Dec 2026 deck (2.0 mi/kWh). The 5th-depot "
            "effect and its hours are for the model's AV share (~5.7% of vehicle miles); a 900-AV fleet is well below that.\n\n"
            + md_table(b, [("Hazard day, existing 4 depots", "label"), ("% change", "pct_vs_baseline"),
                           ("95% low", "lo"), ("95% high", "hi"), ("Trips that can't finish, %", "unfinished_trips_pct")], f)
            + "\n" + md_table(a, [("5th depot", "site"), ("Yearly traffic, % of baseline", "layout_effect_pct"),
                                  ("95% low", "lo"), ("95% high", "hi"),
                                  ("Thousand person-hours / yr", "khours")], g))


if __name__ == "__main__":
    if (sys.argv[1] if len(sys.argv) > 1 else "run") == "run":
        run()
    else:
        c_, a_ = report()
        print(c_[c_.config == "base"].round(2).to_string(index=False))
        print(a_.round(3).to_string(index=False))
