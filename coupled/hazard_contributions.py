"""
hazard_contributions.py -- (a) how much each Failure Mode Table row adds to the yearly rider wait and human delay,
                           (b) does the depot ranking change with a post-COVID ride-hail profile (Chicago 2025)?

NOT YET MOVED TO THE MODEL OF DEC 26, 2026 (one feeder per utility, 1 h switching, remote-assistance queue, on-time
metric). The results in results/ come from the version before it; to rerun them, check out commit 6f6038a.

(a) Frequent rows run inside every ordinary day (rows 1, 2, 4, 5 traffic layer; 3, 6 multi-edge; 8 AV slows clearance).
    Their contribution = ordinary day with all rows - ordinary day with that row switched off (leave-one-out),
    plus an all-off day (hazard-free baseline). Existing 4 depots, 90 ordinary weekdays, same seeds as the deck.
    Rare rows run as scenarios; contribution = rate x days x (scenario - ordinary) / 365 (report.py annualize).
    Row 7b (battery runs out) is endogenous and cannot be switched off cleanly; it stays on in every run.

(b) "chicago": same placement experiment as the deck (7 layouts, 90 ordinary + 25 per scenario, seeds as the deck, 2.0 mi/kWh,
    35-min session), with the AV weekday hourly profile replaced by Chicago's 2025 ride-hail trips
    (data/external/chicago_tnp_2025_hourly.csv). "postcovid": also the human-driver weekday profile replaced by
    2025 NHTS Pacific-division weekday driver car trips (no state code in the 2025 public file).

    python -m coupled.hazard_contributions run
"""
import csv
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import config as C
from . import feeder_sensitivity as FS

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
EXT = os.path.join(HERE, "..", "data", "external")
OUT = os.path.join(RES, "hazard_contrib_runs.csv")
BASE = tuple(C.EXISTING_DEPOTS)
LOO = {"all_on": None, "all_off": "all", "-1": "1", "-2": "2", "-3": "3", "-4": "4", "-5": "5", "-6": "6", "-8": "8"}

_W = {}


def _init():
    FS._init()
    _W.update(FS._W)
    _W["feeder"] = FS._feeder("M0", FS.M0)
    _W["multi"] = dict(C.MULTI_EDGE_ROWS)
    _W["amp"] = C.AMP_P_GIVEN_PRESENT
    c = pd.read_csv(os.path.join(EXT, "chicago_tnp_2025_hourly.csv"))
    prof = dict(_W["prof"])
    prof["av_trips_weekday"] = list(c.weekday_trips / c.weekday_trips.sum())
    _W["prof_chi"] = prof
    hp = pd.read_csv(os.path.join(EXT, "human_profile_2017_vs_2025.csv"))
    pc = dict(prof)
    pc["human_trips_weekday"] = list(hp.pacific2025 / hp.pacific2025.sum())
    pc["human_vmt_weekday"] = list(hp.pacific2025_vmt / hp.pacific2025_vmt.sum())
    _W["prof_post"] = pc


def run_job(job):
    from .scenarios import ordinary
    from .sim import CoupledSim
    C.MULTI_EDGE_ROWS.clear(); C.MULTI_EDGE_ROWS.update(_W["multi"])
    C.AMP_P_GIVEN_PRESENT = _W["amp"]
    off = job.get("off")
    if off in ("3", "6"):
        C.MULTI_EDGE_ROWS.pop(off, None)
    if off == "8":
        C.AMP_P_GIVEN_PRESENT = 0.0
    if off == "all":
        C.MULTI_EDGE_ROWS.clear()
        C.AMP_P_GIVEN_PRESENT = 0.0
    if job["scenario"] == "ordinary":
        ev = ordinary(None)
    else:
        rng = np.random.default_rng([job["seed"], FS.SCEN_ORDER.index(job["scenario"])])
        ev = _W["scen"][job["scenario"]].make(rng)
    prof = {"chicago": _W["prof_chi"], "postcovid": _W["prof_post"]}.get(job["study"], _W["prof"])
    built = tuple(job["built"])
    sim = CoupledSim(job["seed"], [C.WAYMO], {"Waymo": built}, set(built), ev, _W["feeder"], profiles=prof)
    if off in ("1", "2", "4", "5"):
        sim.p.hazards = tuple(r for r in sim.p.hazards if r != off)
    if off == "all":
        sim.p.hazards = ()
    sim.run()
    row = {k: job[k] for k in ("study", "variant", "config", "scenario", "seed")}
    row.update({k: round(v, 4) if isinstance(v, float) else v for k, v in sim.metrics().items()})
    return row


def jobs():
    js = []
    for v, off in LOO.items():
        for s in range(FS.N_ORD):
            js.append(dict(study="loo", variant=v, off=off, config="base", built=BASE, scenario="ordinary", seed=s))
    for study in ("chicago", "postcovid"):
        for cfg, built in FS.CFGS:
            for sc in FS.SCEN_ORDER:
                for s in range(FS.N_ORD if sc == "ordinary" else FS.N_SCEN):
                    js.append(dict(study=study, variant="main", off=None, config=cfg, built=built, scenario=sc, seed=s))
    return js


def run(js, procs=2):
    done = set()
    if os.path.exists(OUT):
        done = {(r["study"], r["variant"], r["config"], r["scenario"], r["seed"]) for r in csv.DictReader(open(OUT))}
    js = [j for j in js if (j["study"], j["variant"], j["config"], j["scenario"], str(j["seed"])) not in done]
    print(f"{len(js)} days to run", flush=True)
    t0, new = time.time(), not os.path.exists(OUT)
    with open(OUT, "a", newline="") as f, Pool(procs, initializer=_init) as pool:
        w = None
        for i, r in enumerate(pool.imap_unordered(run_job, js, chunksize=2)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(r.keys()) if new else next(csv.reader(open(OUT))), extrasaction="ignore", lineterminator="\n")
                if new:
                    w.writeheader()
            w.writerow(r)
            if (i + 1) % 100 == 0:
                f.flush()
                print(f"  {i + 1}/{len(js)} days, {time.time() - t0:.0f} s", flush=True)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    if (sys.argv[1] if len(sys.argv) > 1 else "run") == "run":
        run(jobs())


# ------------------------------------------------------------------ analysis
ROWS = {  # key: (label, group)
    "1": ("1 Human incident, capacity cut", "Traffic incidents"), "2": ("2 Human incident, edge closed", "Traffic incidents"),
    "3": ("3 Human major incident, 3+ edges", "Traffic incidents"), "4": ("4 AV incident, capacity cut", "Traffic incidents"),
    "5": ("5 AV incident, edge closed", "Traffic incidents"), "6": ("6 AV major incident, 3+ edges", "Traffic incidents"),
    "8": ("8 AV slows incident clearance", "Traffic incidents"),
    "rain": ("1b Rain day", "Weather"), "stall": ("7 AV fleet stall (scheduled)", "AV fleet"),
    "line_fault": ("9 Unplanned line outage", "Grid outages"), "med": ("10 Major event day", "Grid outages"),
    "planned": ("11 Planned outage", "Grid outages"), "psps": ("12 PSPS", "Grid outages"),
    "fire1": ("13 Wildfire, 1 edge", "Natural hazards"), "fire3": ("14 Wildfire, 3+ edges + PSPS", "Natural hazards"),
    "flood100": ("15 Flood, 100-yr", "Natural hazards"), "flood500": ("16 Flood, 500-yr", "Natural hazards"),
    "quake": ("18 Earthquake", "Natural hazards"),
}


def contributions(metric="all_rider_wait"):
    """Yearly contribution (per request / per trip) of each hazard row, existing 4 depots.
    Frequent rows: leave-one-out on 90 ordinary days. Rare rows: rate x days x (scenario - ordinary) / 365;
    the 6 grid-related scenarios use the exact P = 0.5 stall model and are split by mechanism (Shapley)."""
    from .report import _rates
    from . import grid_coupling_studies as G
    d = pd.read_csv(OUT)
    loo = d[d.study == "loo"].pivot(index="seed", columns="variant", values=metric)
    rows = []
    for k in ("1", "2", "3", "4", "5", "6", "8"):
        diff = loo["all_on"] - loo[f"-{k}"]
        rows.append(dict(key=k, total=diff.mean(), se=diff.std(ddof=1) / np.sqrt(len(diff)), roads=diff.mean()))
    free, allon = loo["all_off"].mean(), loo["all_on"].mean()
    rem = (allon - free) - sum(r["total"] for r in rows)
    rates = _rates()
    fs = pd.read_csv(os.path.join(RES, "feeder_sensitivity_runs.csv"))
    m0 = fs[(fs.mapping == "M0") & (fs.config == "base")]
    ordv = m0[m0.scenario == "ordinary"][metric].mean()
    sh = G.shapley(pd.read_csv(G.OUT), metric)
    shb = sh[sh.layout == "base"].groupby("scenario")[["roads_only", "full", "depot_power", "dark_signals", "fleet_stall"]].mean()
    for k in ("rain", "stall", "planned", "fire1", "flood100"):
        r, days = rates[k][0], rates[k][1]
        w = r * days / 365
        v = m0[m0.scenario == k][metric].mean()
        rows.append(dict(key=k, total=w * (v - ordv), roads=w * (v - ordv)))
    for k in G.ABL_SCEN:
        r, days = rates[k][0], rates[k][1]
        w = r * days / 365
        g = shb.loc[k]
        rows.append(dict(key=k, total=w * (g["full"] - ordv), roads=w * (g["roads_only"] - ordv),
                         depot=w * g["depot_power"], signals=w * g["dark_signals"], stall=w * g["fleet_stall"]))
    t = pd.DataFrame(rows).fillna(0.0)
    t["label"] = t.key.map(lambda k: ROWS[k][0])
    t["group"] = t.key.map(lambda k: ROWS[k][1])
    t.attrs.update(hazard_free=free, ordinary=allon, interaction=rem)
    return t


def fig_contrib():
    """fig18: yearly share by hazard group (donuts) + frequency vs. consequence (bubbles, iso-risk lines)."""
    from .report import _rates, plt, _hgrid, _note, BLUE, ORANGE, AQUA, YELLOW, INK, INK2, MUTED
    rates = _rates()
    d = pd.read_csv(OUT)
    loo = d[d.study == "loo"]
    groups, pts = {}, {}
    for metric in ("all_rider_wait", "human_delay_per_trip"):
        t = contributions(metric)
        t.to_csv(os.path.join(RES, f"hazard_contributions_{metric}.csv"), index=False)
        l = loo.pivot(index="seed", columns="variant", values=metric)
        inc = (l["all_on"] - l["all_off"])
        g = {"Traffic incidents (rows 1-6, 8)": inc.mean()}
        rare = t[~t.key.isin(["1", "2", "3", "4", "5", "6", "8"])]
        for grp, v in rare.groupby("group").total.sum().items():
            g[{"Weather": "Rain days (1b)", "Grid outages": "Grid outages (9-12)",
               "Natural hazards": "Wildfire, flood, quake (13-18)", "AV fleet": "Scheduled fleet stall (7)"}[grp]] = v
        groups[metric] = (pd.Series(g), l["all_off"].mean(), inc.std(ddof=1) / np.sqrt(len(inc)))
        pts[metric] = t
    gcol = {"Traffic incidents (rows 1-6, 8)": "#5b8bd0", "Rain days (1b)": AQUA, "Grid outages (9-12)": ORANGE,
            "Wildfire, flood, quake (13-18)": YELLOW, "Scheduled fleet stall (7)": MUTED}
    fig = plt.figure(figsize=(14, 7.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[0.75, 1.5], wspace=0.4, hspace=0.35)
    for i, (metric, title, unit) in enumerate((("all_rider_wait", "Rider wait", "min / request"),
                                               ("human_delay_per_trip", "Human-driver delay", "min / trip"))):
        ax = fig.add_subplot(gs[i, 0])
        g, free, se = groups[metric]
        g = g.clip(lower=0)
        g = g[g > 0].sort_values(ascending=False)
        tot = g.sum()
        wedges, _ = ax.pie(g.values, colors=[gcol[k] for k in g.index], startangle=90, counterclock=False,
                           wedgeprops=dict(width=0.38, edgecolor="white"))
        for wdg, (k, v) in zip(wedges, g.items()):
            if v / tot >= 0.05:
                ang = np.deg2rad((wdg.theta1 + wdg.theta2) / 2)
                ax.text(1.32 * np.cos(ang), 1.32 * np.sin(ang), f"{100 * v / tot:.0f}%", ha="center", va="center",
                        fontsize=9, color=INK)
        ax.text(0, 0, f"+{tot:.2f}\n{unit}", ha="center", va="center", fontsize=9.5, color=INK, fontweight="bold")
        ax.set_title(f"{title}: +{tot:.2f} {unit} a year\n(hazard-free day {free:.2f})", fontsize=10)
        if i == 1:
            ax.legend(wedges, list(g.index), fontsize=7.5, frameon=False, loc="upper center",
                      bbox_to_anchor=(0.5, -0.02), ncol=1)
    ax = fig.add_subplot(gs[:, 1])
    t = pts["all_rider_wait"]
    g = groups["all_rider_wait"][0]
    P = [("Traffic incidents", 365.0, g["Traffic incidents (rows 1-6, 8)"], "Traffic incidents (rows 1-6, 8)")]
    lab = {"rain": "Rain day", "line_fault": "Line fault", "planned": "Planned outage", "med": "Major event day",
           "psps": "PSPS", "fire1": "Wildfire, 1 edge", "fire3": "Wildfire 3 + PSPS", "flood100": "Flood 100-yr",
           "flood500": "Flood 500-yr", "quake": "Earthquake", "stall": "Fleet stall"}
    grp_of = {"rain": "Rain days (1b)", "stall": "Scheduled fleet stall (7)", "line_fault": "Grid outages (9-12)",
              "planned": "Grid outages (9-12)", "med": "Grid outages (9-12)", "psps": "Grid outages (9-12)"}
    for _, r in t[~t.key.isin(["1", "2", "3", "4", "5", "6", "8"])].iterrows():
        rate, days = rates[r.key][0], rates[r.key][1]
        x = rate * days
        P.append((lab[r.key], x, r.total, grp_of.get(r.key, "Wildfire, flood, quake (13-18)")))
    for c in (0.001, 0.01, 0.1, 1.0):
        xs = np.logspace(-3.2, 2.8, 50)
        ax.plot(xs, c * 365 / xs, color="#d9d9d9", lw=0.8, zorder=0)
        yl = 0.06
        if c * 365 / yl < 1e3:
            ax.text(c * 365 / yl, yl, f" {c:g} min", fontsize=7, color=INK2, va="bottom", ha="left")
    for name, x, yearly, grp in P:
        y = yearly * 365 / x
        ax.scatter(x, y, s=40 + 2500 * max(yearly, 0), color=gcol[grp], alpha=0.85, edgecolor="white", zorder=3)
        off = {"Earthquake": (6, -12), "Wildfire 3 + PSPS": (6, 6), "Line fault": (6, -12)}.get(name, (6, 4))
        ax.annotate(name, (x, y), xytext=off, textcoords="offset points", fontsize=8, color=INK)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(1e-3, 1e3)
    ax.set_ylim(0.05, 30)
    ax.set_xlabel("days per year the hazard is in effect")
    ax.set_ylabel("extra rider wait on those days (min / request)")
    _hgrid(ax)
    ax.set_title("Frequency vs. consequence, rider wait\n(bubble = yearly contribution; grey lines = equal effect on the yearly average)", fontsize=10)
    fig.suptitle("Which hazards matter most over a year?", x=0.01, ha="left", fontsize=13, fontweight="bold", y=1.02)
    _note(fig, "Existing 4 depots, 2.0 mi/kWh. Traffic incidents: 90 ordinary weekdays with rows 1-6 and 8 on vs off. "
          "Rare rows: rate x days of impact x (scenario - ordinary day) / 365; grid rows, wildfire 3, 500-yr flood and "
          "earthquake use the stall at exactly 50%. Grey lines: equal yearly contribution.", y=-0.06)
    fig.savefig(os.path.join(HERE, "figures", "fig18_hazard_contributions.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)
    return groups, pts


def demand_rerun_table():
    """Yearly change in rider wait for each 5th-depot site under the three demand profiles (results/demand_rerun_ranking.csv)."""
    from .report import annualize, _rates
    names = {3: "West Hollywood", 6: "Downtown LA", 7: "Playa del Rey", 8: "Mid-City", 9: "Hollywood", 10: "Pasadena"}
    rates = _rates()
    fs = pd.read_csv(os.path.join(RES, "feeder_sensitivity_runs.csv"))
    hc = pd.read_csv(OUT)
    rows = []
    for prof, d in (("nhts2017", fs[fs.mapping == "M0"]), ("chicago2025_av", hc[hc.study == "chicago"]),
                    ("chicago2025_av+nhts2025_human", hc[hc.study == "postcovid"])):
        if d.empty:
            continue
        d = d.copy()
        d["variant"] = "main"
        scens = [s for s in rates if s in set(d.scenario)]
        base = annualize(d, "all_rider_wait", "base", "base", rates, scens)[0]
        for c, n in names.items():
            lvl, dd, se = annualize(d, "all_rider_wait", f"+{c}", "base", rates, scens)
            rows.append(dict(profile=prof, site=n, base_wait=base, d_wait=dd, se=se))
        dd, se = annualize(d, "all_rider_wait", "+6", "+9", rates, scens)[1:]
        rows.append(dict(profile=prof, site="Downtown LA minus Hollywood", base_wait=base, d_wait=dd, se=se))
    t = pd.DataFrame(rows)
    t["rank"] = t[t.site != "Downtown LA minus Hollywood"].groupby("profile").d_wait.rank()
    t.to_csv(os.path.join(RES, "demand_rerun_ranking.csv"), index=False)
    return t


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "report":
    fig_contrib()
    print(demand_rerun_table().round(3).to_string(index=False))
