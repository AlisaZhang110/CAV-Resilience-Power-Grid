"""
grid_coupling_studies.py -- coupling ablation, N-1 depot contingency and grid metrics (Dec 2026).

NOT YET MOVED TO THE MODEL OF DEC 26, 2026 (one feeder per utility, 1 h switching, remote-assistance queue, on-time
metric). The results in results/ come from the version before it; to rerun them, check out commit 6f6038a.
Its coupling ablation is replaced by `python -m coupled.experiments ablation`; its N-1 and two-way grid runs stand.

All runs: settings and mapping in config.py, same seeds as the deck.

1. ablation  Which coupling produces each hazard-day result? Full factorial on
               D  grid -> depot power   off (depots never lose power) | onoff (full or nothing) | partial (model)
               S  dark signals cut road capacity   off | on
               T  fleet stall when >= 3 nodes are dark   off | on with P = 1
             The model's P = 0.5 is exactly the average of T = off and T = on (one fleet), which also
             removes the seed imbalance (19 of 25 days stalled instead of half).
             Layouts: existing 4, +Downtown, +Hollywood, +Pasadena. Grid scenarios only.

2. n1        N-1 depot contingency on ordinary weekdays: each built depot out for the whole day
             (= the layout without it). Where does its charging go, and what does that do to the feeder?

3. gridscen  The same two-way grid coupling on line-fault, major-event and PSPS days.

Two-way coupling (n1, gridscen). The coupled model asks the feeder for each depot's RATED load every
minute (one-way: the grid limits the depots, the depots never load the grid differently). Here each
depot asks for (cars plugged in) x 108 kW x SCALE, so cars that move to another depot move load with
them. SCALE = how many real chargers one model charger stands for (the traffic model already uses
model vehicles); 1, 2, 3 = the 2 / 4 / 6-port sizes of fig10. If the feeder curtails a depot, every car
there charges at that share of full speed. The fleet itself is unchanged (15 AVs, 2 model ports).

Grid metrics per day (two-way runs):
  grid_req_mwh / grid_del_mwh / grid_curt_mwh   depot energy requested / delivered / curtailed
  grid_curt_min                                 minutes with any depot curtailed
  grid_vmin_pre, grid_maxload_pre               lowest voltage / highest line loading the depot load
                                                would cause WITHOUT curtailment (stress on the feeder)
  grid_viol_pre_min                             minutes in which it would break a limit
  grid_vmin_post                                lowest voltage after curtailment
  grid_peak_mw                                  highest total depot load delivered
  mwh_N<k>                                      energy delivered at each depot (redistribution matrix)
Note: in feeder.py restoration ignores depot load and depots are curtailed first, so depot load can
never cause a customer outage in this model; its grid cost shows up as curtailment and lost headroom.

    python -m coupled.grid_coupling_studies run
    python -m coupled.grid_coupling_studies report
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
from .sim import GridLink

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")
OUT = os.path.join(RES, "grid_coupling_runs.csv")
BASE = tuple(C.EXISTING_DEPOTS)
SCEN_ORDER = FS.SCEN_ORDER
ABL_SCEN = ["line_fault", "med", "psps", "fire3", "flood500", "quake"]
ABL_LAYOUTS = {"base": BASE, "+6": BASE + (6,), "+9": BASE + (9,), "+10": BASE + (10,)}
N1_LAYOUTS = {"base": BASE, "+6": BASE + (6,), "+9": BASE + (9,), "+8": BASE + (8,), "+10": BASE + (10,)}
GS_SCEN = ["line_fault", "med", "psps"]
GS_LAYOUTS = {"base": BASE, "+6": BASE + (6,), "+9": BASE + (9,)}
SCALES = (1, 2, 3)
N_ABL, N_N1, N_GS = 25, 30, 25

_W = {}


# ------------------------------------------------------------------ grid links
def _link_classes():
    from .sim import CoupledSim, GridLink

    class AblationLink(GridLink):
        """One-way link with the depot coupling switched off or made on/off only."""
        def __init__(self, feeder, built, mode):
            super().__init__(feeder, built)
            self.mode = mode

        def state(self, t_min):
            dark, mw = super().state(t_min)
            if self.mode == "off":
                mw = {n: C.DEPOT_RATED_MW for n in mw}
            elif self.mode == "onoff":
                mw = {n: (C.DEPOT_RATED_MW if v > 1e-9 else 0.0) for n, v in mw.items()}
            return dark, mw

    class TwoWayLink:
        """Depot demand = cars plugged in x port kW x scale, solved every minute."""
        def __init__(self, feeder, built, scale, sim):
            self.feeder, self.built, self.scale, self.sim = feeder, set(built), scale, sim
            self.outages, self.share = [], {n: 1.0 for n in C.NODE_BUS}
            self._t, self._res = None, None
            self.req = self.dlv = self.curt_min = self.viol_min = 0.0
            self.vmin_pre, self.vmin_post, self.maxload_pre, self.peak = 9.0, 9.0, 0.0, 0.0
            self.mwh = {n: 0.0 for n in C.NODE_BUS}

        def set_events(self, events):
            self.outages = [o for ev in events for o in ev.to_outages()]

        def _solve(self, key, demand):
            cache = _W.setdefault("tw_cache", {})
            if key in cache:
                return cache[key]
            lines, buses, sub = key[:3]
            fs = self.feeder.solve(lines, buses, sub, demand)
            dark = frozenset(n for n, b in C.NODE_BUS.items() if b in fs.buses_dark)
            share, dlv = {}, {}
            for n in C.NODE_BUS:
                d = fs.depots[f"N{n}"]
                dlv[n] = d["deliverable_mw"]
                share[n] = (0.0 if not d["energized"] else
                            (d["deliverable_mw"] / d["demand_mw"] if d["demand_mw"] > 1e-9 else 1.0))
            pre = None
            if sub:
                f = self.feeder
                closed = (f.normal_lines - lines) | set(fs.ties_closed)
                on = {f"N{n}": demand[f"N{n}"] for n in C.NODE_BUS if d_on(fs, n)}
                pre = f.power_flow(closed, buses, on)
            vpost = fs.v_min if sub else float("nan")
            res = (dark, share, dlv, pre, vpost)
            cache[key] = res
            return res

        def state(self, t_min):
            if t_min == self._t:
                return self._res
            sim = self.sim
            th = t_min / 60.0
            act = [o for o in self.outages if o.start_h <= th < o.end_h]
            lines = frozenset(o.index for o in act if o.element == "line")
            buses = frozenset(o.index for o in act if o.element == "bus")
            sub = not any(o.element == "substation" for o in act)
            dem = {}
            for n in C.NODE_BUS:
                k = len(sim.charging_at[n]) if n in self.built else 0
                dem[f"N{n}"] = round(k * C.PORT_MW * self.scale, 4)
            key = (lines, buses, sub, tuple(sorted(dem.items())))
            dark, share, dlv, pre, vpost = self._solve(key, dem)
            self.share = share
            req = sum(dem.values())
            got = sum(dlv[n] for n in self.built)
            self.req += req / 60.0
            self.dlv += got / 60.0
            for n in self.built:
                self.mwh[n] += dlv[n] / 60.0
            if req > 1e-9 and got < req - 1e-6:
                self.curt_min += 1
            if sub:
                if pre is None or not pre["ok"]:
                    self.viol_min += 1
                if pre is not None:
                    self.vmin_pre = min(self.vmin_pre, min(pre["vm"].values()))
                    self.maxload_pre = max(self.maxload_pre, pre["max_loading"])
                self.vmin_post = min(self.vmin_post, vpost)
            self.peak = max(self.peak, got)
            mw = {n: share[n] * C.DEPOT_RATED_MW for n in C.NODE_BUS}
            self._t, self._res = t_min, (dark, mw)
            return self._res

        def metrics(self):
            out = dict(grid_req_mwh=self.req, grid_del_mwh=self.dlv, grid_curt_mwh=self.req - self.dlv,
                       grid_curt_min=self.curt_min, grid_viol_pre_min=self.viol_min,
                       grid_vmin_pre=self.vmin_pre if self.vmin_pre < 9 else np.nan,
                       grid_vmin_post=self.vmin_post if self.vmin_post < 9 else np.nan,
                       grid_maxload_pre=self.maxload_pre, grid_peak_mw=self.peak)
            out.update({f"mwh_N{n}": v for n, v in self.mwh.items()})
            return out

    def d_on(fs, n):
        return fs.depots[f"N{n}"]["energized"]

    class TwoWaySim(CoupledSim):
        def depot_rate(self, n):
            base = self.p.charge_kwh_per_min * self.p.mi_per_kwh
            return base * self.grid.share.get(n, 0.0)

    return AblationLink, TwoWayLink, TwoWaySim, CoupledSim


# ------------------------------------------------------------------ worker
def _init():
    FS._init()
    _W.update(FS._W)
    _W["feeder"] = FS._feeder("M0", FS.M0)
    _W["cls"] = _link_classes()


def _events(scen, seed):
    from .scenarios import ordinary
    if scen == "ordinary":
        return ordinary(None)
    rng = np.random.default_rng([seed, SCEN_ORDER.index(scen)])
    return _W["scen"][scen].make(rng)


def run_job(job):
    AblationLink, TwoWayLink, TwoWaySim, CoupledSim = _W["cls"]
    feeder, ev = _W["feeder"], _events(job["scenario"], job["seed"])
    built = tuple(job["built"])
    if job["study"] == "ablation":
        # a coupling that cannot act on this day (no node dark, no depot dark or curtailed, < 3 nodes dark) gives the
        # same day on or off: run it once and reuse it
        g = GridLink(feeder, built)
        g.set_events(ev["grid"])
        st = [g.state(t) for t in range(1440)]
        mws = {round(mw[n], 6) for _, mw in st for n in built}
        D = "off" if mws == {round(C.DEPOT_RATED_MW, 6)} else \
            "partial" if job["D"] == "onoff" and mws <= {0.0, round(C.DEPOT_RATED_MW, 6)} else job["D"]
        key = (job["layout"], job["scenario"], job["seed"], D, job["S"] if any(d for d, _ in st) else "-",
               job["T"] if max(len(d) for d, _ in st) >= C.STALL_DARK_NODES else "-")
        if key in _W.setdefault("memo", {}):
            return {**_W["memo"][key], **{k: job[k] for k in ("D", "S", "T")}}
        C.STALL_ON_DARK_SIGNALS = job["T"] == "on"
        C.STALL_P_GIVEN_DARK = 1.0
        sim = CoupledSim(job["seed"], [C.WAYMO], {"Waymo": built}, set(built), ev, feeder,
                         signals=(job["S"] == "on"), profiles=_W["prof"])
        sim.grid = AblationLink(feeder, built, job["D"])
        sim.grid.set_events(ev["grid"])
        sim.run()
        extra = {}
    else:
        C.STALL_ON_DARK_SIGNALS, C.STALL_P_GIVEN_DARK = False, 0.5
        sim = TwoWaySim(job["seed"], [C.WAYMO], {"Waymo": built}, set(built), ev, feeder, profiles=_W["prof"])
        sim.grid = TwoWayLink(feeder, built, job["scale"], sim)
        sim.grid.set_events(ev["grid"])
        sim.run()
        extra = sim.grid.metrics()
    row = {k: job.get(k, "") for k in ("study", "layout", "out_depot", "scale", "D", "S", "T", "scenario", "seed")}
    row.update({k: round(v, 5) if isinstance(v, float) else v for k, v in sim.metrics().items()})
    row["vmt_empty"] = round(sim.vmt.get("av_empty", 0.0), 2)
    row.update({k: round(v, 5) if isinstance(v, float) else v for k, v in extra.items()})
    if job["study"] == "ablation":
        _W["memo"][key] = row
    return row


def jobs():
    js = []
    for lay, built in ABL_LAYOUTS.items():
        for D in ("off", "onoff", "partial"):
            for S in ("off", "on"):
                for T in ("off", "on"):
                    for sc in ABL_SCEN:
                        for s in range(N_ABL):
                            js.append(dict(study="ablation", layout=lay, out_depot="", scale=1, D=D, S=S, T=T,
                                           scenario=sc, seed=s, built=built))
    for scale in SCALES:
        for lay, built in N1_LAYOUTS.items():
            for out in (None,) + built:
                b = tuple(x for x in built if x != out)
                for s in range(N_N1):
                    js.append(dict(study="n1", layout=lay, out_depot=out or "", scale=scale, scenario="ordinary",
                                   seed=s, built=b))
        for lay, built in GS_LAYOUTS.items():
            for sc in GS_SCEN:
                for s in range(N_GS):
                    js.append(dict(study="gridscen", layout=lay, out_depot="", scale=scale, scenario=sc,
                                   seed=s, built=built))
    return js


def _key(r):
    return tuple(str(r[k]) for k in ("study", "layout", "out_depot", "scale", "D", "S", "T", "scenario", "seed"))


def run(js, procs=2):
    os.makedirs(RES, exist_ok=True)
    done = set()
    if os.path.exists(OUT):
        done = {_key(r) for r in csv.DictReader(open(OUT))}
    js = [j for j in js if _key({k: ("" if j.get(k) is None else j.get(k, "")) for k in
                                 ("study", "layout", "out_depot", "scale", "D", "S", "T", "scenario", "seed")})
          not in done]
    js.sort(key=lambda j: (j["study"], j["layout"], j["scenario"], j["seed"]))     # keeps an ablation day's 12 cases together
    print(f"{len(js)} days to run", flush=True)
    t0 = time.time()
    new = not os.path.exists(OUT)
    fields = None
    with open(OUT, "a", newline="") as f, Pool(procs, initializer=_init) as pool:
        w = None
        for i, r in enumerate(pool.imap_unordered(run_job, js, chunksize=12)):
            if w is None:
                fields = list(r.keys())
                for n in C.NODE_BUS:
                    for k in (f"mwh_N{n}",):
                        if k not in fields:
                            fields.append(k)
                for k in ("grid_req_mwh", "grid_del_mwh", "grid_curt_mwh", "grid_curt_min", "grid_viol_pre_min",
                          "grid_vmin_pre", "grid_vmin_post", "grid_maxload_pre", "grid_peak_mw"):
                    if k not in fields:
                        fields.append(k)
                w = csv.DictWriter(f, fieldnames=fields if new else next(csv.reader(open(OUT))), restval="", extrasaction="ignore", lineterminator="\n")
                if new:
                    w.writeheader()
            w.writerow(r)
            if (i + 1) % 100 == 0:
                f.flush()
                print(f"  {i + 1}/{len(js)} days, {time.time() - t0:.0f} s", flush=True)
    print(f"done in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "run"
    if what == "run":
        run(jobs())
    elif what == "time":
        OUT = os.path.join(RES, "_gc_timing.csv")
        js = jobs()
        pick = [j for j in js if j["seed"] == 0 and (j["study"] != "ablation" or (j["layout"] == "base"))]
        run(pick[:40] + [j for j in js if j["study"] == "gridscen" and j["seed"] == 0 and j["scale"] == 3])


# ------------------------------------------------------------------ analysis
ABL_LABEL = {"line_fault": "Line fault (9)", "med": "Major event day (10)", "psps": "PSPS (12)",
             "fire3": "Wildfire 3 edges + PSPS (14)", "flood500": "Flood 500-yr (16)", "quake": "Earthquake (18)"}


def _abl_table(df, metric):
    """f[layout, scen][(D, S, T)] with T in {0, 0.5, 1}; T = 0.5 is the model's P = 0.5 (exact average)."""
    a = df[df.study == "ablation"]
    m = a.groupby(["layout", "scenario", "D", "S", "T", "seed"])[metric].mean()
    return m


def shapley(df, metric):
    """Shapley contribution of depot power (off->partial), dark signals (off->on), stall (P 0->0.5)
    to the change from the roads-only model, per layout x scenario x seed (paired), then averaged."""
    m = _abl_table(df, metric).unstack(["D", "S", "T"])
    rows = []

    def f(r, d, s, t):           # t in {0, 0.5}
        if t == 0:
            return r[(d, s, "off")]
        return 0.5 * (r[(d, s, "off")] + r[(d, s, "on")])
    players = ("D", "S", "T")
    lv = {"D": ("off", "partial"), "S": ("off", "on"), "T": (0, 0.5)}
    import itertools
    perms = list(itertools.permutations(players))
    for idx, r in m.iterrows():
        lay, sc, seed = idx
        base = f(r, "off", "off", 0)
        phi = {p: 0.0 for p in players}
        for order in perms:
            cur = {"D": "off", "S": "off", "T": 0}
            prev = base
            for p in order:
                cur[p] = lv[p][1]
                v = f(r, cur["D"], cur["S"], cur["T"])
                phi[p] += (v - prev) / len(perms)
                prev = v
        full = f(r, "partial", "on", 0.5)
        rows.append(dict(layout=lay, scenario=sc, seed=seed, roads_only=base, full=full,
                         depot_power=phi["D"], dark_signals=phi["S"], fleet_stall=phi["T"],
                         partial_vs_onoff=full - f(r, "onoff", "on", 0.5),
                         model_p050=full, model_seedimbalanced=None))
    return pd.DataFrame(rows)


def _mse(x):
    x = pd.Series(x).dropna()
    return x.mean(), x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0


def report():
    df = pd.read_csv(OUT)
    out = {}
    # ---- ablation: base layout contributions, and site gains
    for metric in ("all_rider_wait", "human_delay_per_trip"):
        sh = shapley(df, metric)
        g = sh.groupby(["layout", "scenario"]).agg(["mean"]).droplevel(1, axis=1).reset_index()
        g.to_csv(os.path.join(RES, f"ablation_{metric}.csv"), index=False)
        # site gain decomposition = Shapley(site) - Shapley(base), paired by seed
        b = sh[sh.layout == "base"].set_index(["scenario", "seed"])
        rows = []
        for lay in ("+6", "+9", "+10"):
            s = sh[sh.layout == lay].set_index(["scenario", "seed"])
            d = (s[["roads_only", "full", "depot_power", "dark_signals", "fleet_stall"]] -
                 b[["roads_only", "full", "depot_power", "dark_signals", "fleet_stall"]]).dropna()
            for sc, dd in d.groupby(level=0):
                row = dict(layout=lay, scenario=sc)
                for c in dd.columns:
                    row[c], row[c + "_se"] = _mse(dd[c])
                rows.append(row)
        pd.DataFrame(rows).to_csv(os.path.join(RES, f"ablation_site_gain_{metric}.csv"), index=False)
        out[metric] = (g, pd.DataFrame(rows))
    # ---- N-1 depot
    n1 = df[df.study == "n1"].copy()
    n1["out_depot"] = n1.out_depot.fillna("").astype(str).str.replace(".0", "", regex=False)
    rows, red = [], []
    for (sc, lay), g in n1.groupby(["scale", "layout"]):
        intact = g[g.out_depot == ""].set_index("seed")
        for od, go in g[g.out_depot != ""].groupby("out_depot"):
            go = go.set_index("seed")
            r = dict(scale=sc, layout=lay, out_depot=int(od))
            for mtr in ("all_rider_wait", "all_unserved_pct", "charge_queue_min", "vmt_empty",
                        "grid_curt_mwh", "grid_curt_min", "grid_viol_pre_min", "grid_del_mwh"):
                r[f"d_{mtr}"], r[f"d_{mtr}_se"] = _mse(go[mtr] - intact[mtr])
            r["vmin_pre"] = go.grid_vmin_pre.mean()
            r["vmin_pre_intact"] = intact.grid_vmin_pre.mean()
            r["maxload_pre"] = go.grid_maxload_pre.mean()
            r["maxload_pre_intact"] = intact.grid_maxload_pre.mean()
            r["lost_mwh_at_out"] = intact[f"mwh_N{int(od)}"].mean()
            rows.append(r)
            for k in C.NODE_BUS:
                col = f"mwh_N{k}"
                if intact[col].mean() > 1e-6 or go[col].mean() > 1e-6:
                    red.append(dict(scale=sc, layout=lay, out_depot=int(od), to_depot=k,
                                    d_mwh=(go[col] - intact[col]).mean(), intact_mwh=intact[col].mean()))
        ri = dict(scale=sc, layout=lay, out_depot=0)
        for mtr in ("all_rider_wait", "grid_curt_mwh", "grid_curt_min", "grid_viol_pre_min", "grid_del_mwh",
                    "grid_vmin_pre", "grid_maxload_pre"):
            ri[mtr] = intact[mtr].mean()
        rows.append(ri)
    n1t = pd.DataFrame(rows)
    redt = pd.DataFrame(red)
    n1t.to_csv(os.path.join(RES, "n1_depot.csv"), index=False)
    redt.to_csv(os.path.join(RES, "n1_redistribution.csv"), index=False)
    # ---- grid scenarios, two-way
    gs = df[df.study == "gridscen"]
    gst = gs.groupby(["scale", "layout", "scenario"])[[
        "all_rider_wait", "grid_req_mwh", "grid_curt_mwh", "grid_curt_min", "grid_viol_pre_min",
        "grid_vmin_pre", "grid_vmin_post", "grid_maxload_pre", "grid_peak_mw", "depot_dark_h"]].mean().reset_index()
    gst.to_csv(os.path.join(RES, "gridscen_two_way.csv"), index=False)
    return out, n1t, redt, gst


# ------------------------------------------------------------------ figures
def figures():
    from .report import plt, _vgrid, _hgrid, _note, NAMES, BLUE, ORANGE, AQUA, YELLOW, INK, INK2, MUTED, GRID
    df = pd.read_csv(OUT)
    scen = ["line_fault", "med", "psps", "fire3", "flood500", "quake"]
    parts = [("depot_power", "depot loses power", BLUE), ("dark_signals", "dark signals slow roads", ORANGE),
             ("fleet_stall", "fleet stall (P = 0.5)", YELLOW)]

    # ---- fig13: ablation
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 4.8), gridspec_kw=dict(wspace=0.95))
    for ax, metric, title, unit in ((axes[0], "all_rider_wait", "Rider wait, existing 4 depots", "min per request"),
                                    (axes[1], "human_delay_per_trip", "Human-driver delay, existing 4 depots",
                                     "min per trip")):
        sh = shapley(df, metric)
        g = sh[sh.layout == "base"].groupby("scenario")[["roads_only", "full"] + [p for p, _, _ in parts]].mean()
        y = np.arange(len(scen))
        for i, sc in enumerate(scen):
            pos, neg = 0.0, 0.0
            for p, lab, col in parts:
                v = g.loc[sc, p]
                left = pos if v >= 0 else neg + v
                ax.barh(i, v if v >= 0 else -v, left=left, height=0.55, color=col,
                        label=lab if i == 0 else None)
                if v >= 0:
                    pos += v
                else:
                    neg += v
            ax.text(max(pos, 0) + 0.08, i, f"{g.loc[sc, 'roads_only']:.1f} \u2192 {g.loc[sc, 'full']:.1f}",
                    va="center", fontsize=8, color=INK2)
        ax.axvline(0, color=INK2, lw=1)
        ax.set_yticks(y, [ABL_LABEL[s] for s in scen])
        ax.invert_yaxis()
        _vgrid(ax)
        ax.set_xlabel(f"added to the roads-only day ({unit})")
        ax.set_title(title, fontsize=11)
        xl = ax.get_xlim()
        ax.set_xlim(xl[0], xl[1] + 1.6)
    axes[0].legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=3)
    # site gains on PSPS / MED days
    ax = axes[2]
    sh = shapley(df, "all_rider_wait")
    num = ["roads_only", "full"] + [p for p, _, _ in parts]
    b = sh[sh.layout == "base"].set_index(["scenario", "seed"])[num]
    labels, k = [], 0
    for lay in ("+6", "+9", "+10"):
        s = sh[sh.layout == lay].set_index(["scenario", "seed"])[num]
        for sc in ("med", "fire3"):
            d = (s - b).loc[sc][["roads_only", "full"] + [p for p, _, _ in parts]]
            dd = d.mean()
            pos, neg = 0.0, 0.0
            ro = dd["roads_only"]
            ax.barh(k, ro, height=0.55, color=GRID, label="road network only" if k == 0 else None)
            pos, neg = (ro, 0.0) if ro >= 0 else (0.0, ro)
            cur = ro
            for p, lab, col in parts:
                v = dd[p]
                ax.barh(k, v, left=cur, height=0.55, color=col)
                cur += v
            se = d["full"].std(ddof=1) / np.sqrt(len(d))
            ax.errorbar(dd["full"], k, xerr=1.96 * se, fmt="o", color=INK, ms=4, capsize=2,
                        label="with all couplings (95% CI)" if k == 0 else None)
            labels.append(f"+{NAMES[int(lay[1:])]}, {'wildfire 3' if sc == 'fire3' else 'MED'}")
            k += 1
    ax.axvline(0, color=INK2, lw=1)
    ax.set_yticks(range(k), labels, fontsize=8.5)
    ax.invert_yaxis()
    _vgrid(ax)
    ax.set_xlabel("change in rider wait vs. existing 4 (min)")
    ax.set_title("Where each site's gain goes on grid days", fontsize=11)
    ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=1)
    fig.suptitle("Which coupling produces the hazard-day results?", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", y=1.03)
    _note(fig, "Shapley split of each coupling's effect (order-independent), paired by seed, 25 days per scenario. "
          "Stall at exactly P = 0.5 (average of always / never). 2.0 mi/kWh.", y=-0.2)
    fig.savefig(os.path.join(FIG, "fig13_coupling_ablation.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)

    # ---- fig14: N-1 depot and grid stress
    n1 = pd.read_csv(os.path.join(RES, "n1_depot.csv"))
    red = pd.read_csv(os.path.join(RES, "n1_redistribution.csv"))
    fig, axes = plt.subplots(1, 3, figsize=(17.5, 4.8), gridspec_kw=dict(wspace=0.95, width_ratios=[1, 1.1, 1.1]))
    ax = axes[0]
    r = red[(red.scale == 1) & (red.layout == "+6")]
    lost = r[r.out_depot == r.to_depot].set_index("out_depot").d_mwh * -1
    mat = r[r.out_depot != r.to_depot].pivot(index="out_depot", columns="to_depot", values="d_mwh")
    mat = mat.div(lost, axis=0) * 100
    order = [1, 2, 4, 5, 6]
    mat = mat.reindex(index=order, columns=order)
    im = ax.imshow(mat.values, cmap="Blues", vmin=0, vmax=100)
    for i in range(len(order)):
        for j in range(len(order)):
            v = mat.values[i, j]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=8,
                        color="white" if v > 60 else INK)
    ax.set_xticks(range(len(order)), [NAMES[n] for n in order], rotation=40, ha="right", fontsize=8)
    ax.set_yticks(range(len(order)), [NAMES[n] for n in order], fontsize=8)
    ax.set_xlabel("picks up the charging")
    ax.set_ylabel("depot out all day")
    ax.set_title("Where a lost depot's charging goes\n(+Downtown layout, 1x load)", fontsize=11)
    ax = axes[1]
    w = n1[(n1.scale == 1) & (n1.out_depot > 0)]
    lays = ["base", "+6", "+9"]
    k, yt = 0, []
    for lay in lays:
        sub = w[w.layout == lay].sort_values("out_depot")
        for _, rr in sub.iterrows():
            new = lay != "base" and int(rr.out_depot) == int(lay[1:])
            ax.barh(k, rr.d_all_rider_wait, height=0.6, color=ORANGE if new else BLUE,
                    xerr=1.96 * rr.d_all_rider_wait_se, error_kw=dict(ecolor=INK2, lw=1, capsize=2))
            yt.append(f"{'existing 4' if lay == 'base' else '+' + NAMES[int(lay[1:])]}: lose {NAMES[int(rr.out_depot)]}")
            k += 1
        k += 0.5
    ax.set_yticks([i for i in np.arange(k) if i == int(i)][:len(yt)], yt, fontsize=7.5)
    ax.set_yticks(np.concatenate([np.arange(4), 4.5 + np.arange(5), 10 + np.arange(5)]), yt, fontsize=7.5)
    ax.invert_yaxis()
    ax.axvline(0, color=INK2, lw=1)
    _vgrid(ax)
    ax.set_xlabel("change in rider wait vs. all depots up (min)")
    ax.set_title("N-1 depot: one depot out for a weekday", fontsize=11)
    ax = axes[2]
    it = n1[n1.out_depot == 0]
    lays = ["base", "+6", "+9", "+8", "+10"]
    xs = np.arange(len(lays))
    for i, (sc, col) in enumerate(((1, GRID), (2, "#a9c8ee"), (3, BLUE))):
        vals = [it[(it.layout == l) & (it.scale == sc)].grid_curt_min.mean() for l in lays]
        ax.bar(xs + (i - 1) * 0.26, vals, width=0.26, color=col,
               label=f"{sc}x load ({sc * 2} ports, {sc * 0.216:.2f} MW per depot)")
        outc = [n1[(n1.layout == l) & (n1.scale == sc) & (n1.out_depot == 5)] for l in lays]
        ov = [(o.d_grid_curt_min.mean() + v) if len(o) else np.nan for o, v in zip(outc, vals)]
        ax.scatter(xs + (i - 1) * 0.26, ov, marker="_", s=120, color=INK, zorder=3,
                   label="same, with Culver City out" if i == 2 else None)
    ax.set_xticks(xs, ["existing 4" if l == "base" else "+" + NAMES[int(l[1:])] for l in lays], rotation=20,
                  ha="right", fontsize=8.5)
    _hgrid(ax)
    ax.set_ylabel("minutes per weekday with a depot curtailed")
    ax.set_title("Grid stress grows with depot size", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=1)
    fig.suptitle("N-1 depot contingency and grid loading (two-way coupling)", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", y=1.04)
    _note(fig, "Ordinary weekdays, 30 per case, paired seeds. Depot load = cars plugged in x 108 kW x scale; the "
          "feeder curtails depots before customers. IEEE 33-bus placeholder mapping. 2.0 mi/kWh.\n"
          "Heatmap: share of the lost depot's daily charging energy picked up by each other depot; shares outside "
          "0-100% are day-to-day noise (30 paired days).", y=-0.32)
    fig.savefig(os.path.join(FIG, "fig14_n1_depot_grid.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "report":
    report()
    figures()
