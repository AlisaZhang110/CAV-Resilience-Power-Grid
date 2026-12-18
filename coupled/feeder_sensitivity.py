"""
feeder_sensitivity.py -- does the placement ranking depend on the node <-> feeder-bus mapping?

The IEEE 33-bus feeder has no geography, so config.NODE_BUS is an [ASSUMPTION]. This script reruns
the placement experiment (base 4 depots + one candidate, Waymo only) under other mappings:

  M0          the mapping in config.py (reference)
  dt_mid      Downtown (6) and Mid-City (8) swap buses: Downtown leaves the substation-adjacent bus 2
  hwd_psps    Hollywood (9) back inside the PSPS zone (the pre-Dec-18 base case: a PSPS darkens the
              whole WUI zone). The base case leaves Hollywood out because LADWP does not run
              proactive PSPS (config.set_psps_zone).
  both        dt_mid + hwd_psps
  R1..Rk      random mappings that keep every node's hazard zone (WUI nodes on WUI buses, Culver City
              on a 500-yr floodplain bus, Playa del Rey on the 100-yr bus 23, everyone else on a
              non-zone bus) but draw its electrical position at random -> pure feeder-position effect.
              Hollywood then moves to the head of its WUI lateral (bus 18 or 29; whoever sat there takes
              Hollywood's bus), so a PSPS on the rest of the zone cannot cut it off.

Energy: 2.0 mi/kWh and a 35-min session in depot choice (the settings used in the Dec 2026 deck;
the repo's main branch still has 3.5 mi/kWh and 20 min). Patched at runtime, no other file changes.

Only scenarios with grid events can depend on the mapping (line fault, planned, MED, PSPS, wildfire
3-edge, both floods). Ordinary, rain, wildfire 1-edge, fleet stall and earthquake (whole substation
lost -> every bus dark under any mapping) are run once under M0 and reused for every mapping.

    python -m coupled.feeder_sensitivity run [n_random]
    python -m coupled.feeder_sensitivity report
"""
import csv
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

from . import config as C
from grid_layer import params as GP

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(RES, "feeder_sensitivity_runs.csv")

MI_PER_KWH = 2.0      # [SRC] deck slide 21 (EV news-site estimate 50-60 kWh/100 mi)
SESSION_MIN = 35.0    # deck appendix A5: session ~35 min at 3.6 mi/min

SCEN_ORDER = ["ordinary", "rain", "line_fault", "planned", "med", "psps", "fire1", "fire3",
              "flood100", "flood500", "quake", "stall"]
MAP_DEP = ["line_fault", "planned", "med", "psps", "fire3", "flood100", "flood500"]
MAP_INDEP = ["ordinary", "rain", "fire1", "quake", "stall"]
BASE = tuple(C.EXISTING_DEPOTS)
CFGS = [("base", BASE)] + [(f"+{c}", BASE + (c,)) for c in C.CANDIDATE_SITES]
N_ORD, N_SCEN = 90, 25          # same seeds as the deck (0-89 ordinary, 0-24 per scenario)

M0 = dict(C.NODE_BUS)
WUI_B = list(GP.ZONE_BUSES["WUI"])
F500_B = [b for b in GP.ZONE_BUSES["floodplain_500yr"] if b not in GP.ZONE_BUSES["floodplain_100yr"]]
ZONE_ALL = set(WUI_B) | set(GP.ZONE_BUSES["floodplain_500yr"])
FREE_B = [b for b in range(1, 33) if b not in ZONE_ALL]          # bus 0 = substation
WUI_NODES, PLAIN_NODES = (1, 9, 10), (2, 3, 4, 6, 8)


def targeted():
    dt = dict(M0); dt[6], dt[8] = M0[8], M0[6]
    return {"M0": M0, "dt_mid": dt, "hwd_psps": dict(M0), "both": dict(dt)}


HWD_IN_PSPS = {"hwd_psps", "both"}      # mappings where the PSPS zone still includes Hollywood


def _hwd_to_head(m):
    """Move Hollywood (9) to the head bus of its WUI lateral; the node there takes Hollywood's old bus."""
    b = m[9]
    head = 18 if b in (18, 19, 20, 21) else 29
    other = [n for n, bb in m.items() if bb == head and n != 9]
    if other:
        m[other[0]] = b
    m[9] = head
    return m


def random_maps(k, seed=2026):
    rng = np.random.default_rng(seed)
    out = {}
    for i in range(1, k + 1):
        m = {7: 23, 5: int(rng.choice(F500_B))}
        for n, b in zip(WUI_NODES, rng.choice(WUI_B, size=3, replace=False)):
            m[n] = int(b)
        for n, b in zip(PLAIN_NODES, rng.choice(FREE_B, size=5, replace=False)):
            m[n] = int(b)
        out[f"R{i}"] = dict(sorted(_hwd_to_head(m).items()))
    return out


# ------------------------------------------------------------------ worker
_W = {}


def _patch():
    """2.0 mi/kWh and 35-min session, without editing sim.py."""
    from . import sim as S
    if getattr(S, "_fs_patched", False):
        return
    P0 = S.Params
    S.Params = lambda: P0(mi_per_kwh=MI_PER_KWH)

    def nearest_charger(self, node, co=None):
        dist, _ = self.routes()
        best = None
        for c in self.working_chargers():
            if co is not None and c not in self.access[co]:
                continue
            if c not in dist[node]:
                continue
            busy = len(self.charging_at[c]) + len(self.charge_queue[c])
            wait = max(0, busy - C.PORTS_PER_DEPOT + 1) * SESSION_MIN / C.PORTS_PER_DEPOT
            frac = self.depot_mw[c] / C.DEPOT_RATED_MW
            slow = SESSION_MIN * (1.0 / max(frac, 0.05) - 1.0)
            score = dist[node][c] + wait + slow
            if best is None or score < best[0]:
                best = (score, c)
        return best[1] if best else None

    S.CoupledSim.nearest_charger = nearest_charger
    S._fs_patched = True


def _set_map(m, name="M0"):
    C.NODE_BUS.clear(); C.NODE_BUS.update(m)            # mutate in place: sim.py reads C.NODE_BUS
    C.set_psps_zone(m, exempt=() if name in HWD_IN_PSPS else C.NO_PSPS_NODES)
    GP.DEPOTS.clear()
    for n, b in m.items():
        GP.DEPOTS[f"N{n}"] = dict(bus=b, rated_mw=C.DEPOT_RATED_MW, road_node=n)


def _init():
    from av_traffic_sim_tod import load_profiles
    from .scenarios import build_scenarios
    from grid_layer.feeder import Feeder
    _patch()
    _W["prof"] = load_profiles()
    _W["feeders"] = {}
    _set_map(M0)
    _W["scen"] = build_scenarios(Feeder())             # line rates do not depend on depot buses


def _feeder(name, m):
    from grid_layer.feeder import Feeder
    _set_map(m, name)
    if name not in _W["feeders"]:
        _W["feeders"][name] = Feeder()
    return _W["feeders"][name]


def run_job(job):
    from .scenarios import ordinary
    from .sim import CoupledSim
    feeder = _feeder(job["mapping"], job["map"])
    if job["scenario"] == "ordinary":
        ev = ordinary(None)
    else:
        rng = np.random.default_rng([job["seed"], SCEN_ORDER.index(job["scenario"])])
        ev = _W["scen"][job["scenario"]].make(rng)
    sim = CoupledSim(job["seed"], [C.WAYMO], {"Waymo": job["built"]}, set(job["built"]), ev,
                     feeder, profiles=_W["prof"]).run()
    row = {k: job[k] for k in ("mapping", "config", "scenario", "seed")}
    row["variant"] = "main"
    row.update({k: round(v, 4) if isinstance(v, float) else v for k, v in sim.metrics().items()})
    return row


def jobs_for(maps, include_indep):
    jobs = []
    for mname, m in maps.items():
        scens = MAP_DEP + (MAP_INDEP if include_indep else [])
        for cfg, built in CFGS:
            for sc in scens:
                for s in range(N_ORD if sc == "ordinary" else N_SCEN):
                    jobs.append(dict(mapping=mname, map=m, config=cfg, built=built, scenario=sc, seed=s))
    jobs.sort(key=lambda j: j["mapping"])               # keeps each worker on few feeders
    return jobs


def run(jobs, procs=2):
    os.makedirs(RES, exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        done = {(r["mapping"], r["config"], r["scenario"], str(r["seed"])) for r in csv.DictReader(open(OUT))}
    jobs = [j for j in jobs if (j["mapping"], j["config"], j["scenario"], str(j["seed"])) not in done]
    print(f"{len(jobs)} days to run ({len(done)} already in {os.path.basename(OUT)})", flush=True)
    t0 = time.time()
    new = not os.path.exists(OUT)
    with open(OUT, "a", newline="") as f, Pool(procs, initializer=_init) as pool:
        w = None
        for i, r in enumerate(pool.imap_unordered(run_job, jobs, chunksize=4)):
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(r.keys()), extrasaction="ignore")
                if new:
                    w.writeheader()
            w.writerow(r)
            if (i + 1) % 100 == 0:
                f.flush()
                print(f"  {i + 1}/{len(jobs)} days, {time.time() - t0:.0f} s", flush=True)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


# ------------------------------------------------------------------ report
def report():
    from .report import annualize, paired, _rates
    df = pd.read_csv(OUT)
    rates = _rates()
    maps = {**targeted(), **random_maps(int(os.environ.get("FS_NRANDOM", "8")))}
    ref = df[df.mapping == "M0"]
    scens = [s for s in SCEN_ORDER if s != "ordinary" and s in rates]
    out, pairs = [], []
    for mname, m in maps.items():
        sub = df[df.mapping == mname]
        if sub.empty:
            continue
        # reuse mapping-independent scenarios from M0
        d = pd.concat([sub[sub.scenario.isin(MAP_DEP)], ref[ref.scenario.isin(MAP_INDEP)]])
        for cfg, _ in CFGS[1:]:
            lw, dw, sw = annualize(d, "all_rider_wait", cfg, "base", rates, scens)
            row = dict(mapping=mname, config=cfg, site=int(cfg[1:]), annual_wait=lw, d_annual=dw, se=sw)
            for s in ("med", "psps", "fire3", "line_fault", "flood500"):
                row[f"d_{s}"] = paired(d, "all_rider_wait", cfg, "base", s)[0]
            out.append(row)
        dd, ds = annualize(d, "all_rider_wait", "+6", "+9", rates, scens)[1:]
        dp, dps, _ = paired(d, "all_rider_wait", "+6", "+9", "psps")
        dm, dms, _ = paired(d, "all_rider_wait", "+6", "+9", "med")
        pairs.append(dict(mapping=mname, dt_bus=m[6], hwd_bus=m[9], d_annual_dt_minus_hwd=dd, se=ds,
                          d_psps=dp, se_psps=dps, d_med=dm, se_med=dms))
    t = pd.DataFrame(out)
    t["rank"] = t.groupby("mapping").d_annual.rank()
    p = pd.DataFrame(pairs)
    t.to_csv(os.path.join(RES, "feeder_sensitivity_placement.csv"), index=False)
    p.to_csv(os.path.join(RES, "feeder_sensitivity_dt_vs_hwd.csv"), index=False)
    pd.DataFrame([dict(mapping=k, **{f"node{n}": b for n, b in v.items()}) for k, v in maps.items()]) \
        .to_csv(os.path.join(RES, "feeder_sensitivity_mappings.csv"), index=False)
    return t, p


def fig_sensitivity(t, p, path):
    """Left: annual Δ wait per candidate under every mapping. Right: Downtown − Hollywood per mapping."""
    from .report import plt, _vgrid, _note, NAMES, BLUE, ORANGE, AQUA, INK, INK2, MUTED
    order = t[t.mapping == "M0"].sort_values("d_annual").site.tolist()
    style = {"M0": (BLUE, "o", "your mapping (config.py)"), "dt_mid": (ORANGE, "s", "Downtown <-> Mid-City buses"),
             "hwd_psps": (AQUA, "D", "Hollywood inside PSPS zone"), "both": (INK, "^", "both changes")}
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw=dict(wspace=0.55, width_ratios=[1.15, 1]))
    ax = axes[0]
    rnd = t[t.mapping.str.startswith("R")]
    for i, s in enumerate(order):
        v = rnd[rnd.site == s].d_annual.values
        ax.scatter(v, np.full(len(v), i) + 0.0, s=14, color=MUTED, alpha=0.7, zorder=2,
                   label="random positions, same hazard zones" if i == 0 else None)
        for k, (c, mk, lab) in style.items():
            r = t[(t.mapping == k) & (t.site == s)]
            if r.empty:
                continue
            off = {"M0": -0.27, "dt_mid": -0.09, "hwd_psps": 0.09, "both": 0.27}[k]
            ax.errorbar(r.d_annual, i + off, xerr=1.96 * r.se, fmt=mk, color=c, ms=5, lw=1, capsize=2,
                        label=lab if i == 0 else None, zorder=3)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(range(len(order)), [f"+{NAMES[s]}" for s in order])
    ax.invert_yaxis()
    _vgrid(ax)
    ax.set_xlabel("change in annual-weighted rider wait vs. existing 4 depots (min)")
    ax.set_title("Ranking of the 5th depot under other feeder mappings", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.16), ncol=2)

    ax = axes[1]
    pp = p.copy()
    pp["label"] = [style[m][2] if m in style else f"random {m}" for m in pp.mapping]
    pp = pp.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(pp))
    for col, se, c, mk, lab, off in (("d_annual_dt_minus_hwd", "se", BLUE, "o", "annual", -0.15),
                                      ("d_psps", "se_psps", ORANGE, "s", "PSPS day", 0.15)):
        ax.errorbar(pp[col], y + off, xerr=1.96 * pp[se], fmt=mk, color=c, ms=4.5, lw=1, capsize=2, label=lab)
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(y, pp.label, fontsize=8)
    _vgrid(ax)
    ax.set_xlabel("Downtown − Hollywood rider wait (min); < 0 = Downtown better")
    ax.set_title("Downtown vs. Hollywood", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    fig.suptitle("Does the depot ranking depend on which feeder bus each node sits on?", x=0.01, ha="left",
                 fontsize=13, fontweight="bold", y=1.03)
    _note(fig, "2.0 mi/kWh. Only grid scenarios rerun per mapping (line fault, planned, MED, PSPS, wildfire 3-edge, "
          "floods); others reused. 25 days per scenario, paired seeds. Whiskers: 95% CI.", y=-0.2)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "run"
    if what == "run":
        k = int(sys.argv[2]) if len(sys.argv) > 2 else 8
        maps_t, maps_r = targeted(), random_maps(k)
        jobs = jobs_for({"M0": maps_t["M0"]}, include_indep=True)
        jobs += jobs_for({n: m for n, m in maps_t.items() if n != "M0"}, include_indep=False)
        jobs += jobs_for(maps_r, include_indep=False)
        run(jobs)
    elif what == "time":       # quick timing / sanity run
        jobs = [j for j in jobs_for({"M0": M0}, include_indep=True) if j["seed"] < 2]
        OUT = os.path.join(RES, "_fs_timing.csv")
        t0 = time.time(); run(jobs); print(f"{len(jobs)} jobs {time.time() - t0:.0f}s")
    elif what == "report":
        t, p = report()
        print(p.to_string(index=False))
        fig_sensitivity(t, p, os.path.join(HERE, "figures", "fig12_feeder_sensitivity.png"))
