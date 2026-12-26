"""
report.py -- turn experiment results into tables and figures.

    python -m coupled.report            # after `python -m coupled.experiments all`

Writes coupled/results/*_summary.csv, coupled/results/summary.md and coupled/figures/*.png.

Headline metric: % of ride requests picked up within 20 minutes ("on time"). Second: mean wait, capped at 20 minutes, with
20 for a request that is never picked up.

Annual weighting (hazard-conditioned sampling, see scenarios.py):
    annual mean = ordinary mean + sum_s rate_s x days_s x (scenario mean - ordinary mean) / 365
Differences between configurations are PAIRED by seed (common random numbers).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from . import config as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES, FIG = os.path.join(HERE, "results"), os.path.join(HERE, "figures")

# palette: dataviz reference instance, light mode (validated: scripts/validate_palette.js)
SURF, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
DIVERGING = LinearSegmentedColormap.from_list(
    "bluegrayred", ["#184f95", "#5598e7", "#cde2fb", "#f0efec", "#f7c9c5", "#e66767", "#a8302f"])
NAMES = {1: "Santa Monica", 2: "Sawtelle", 3: "West Hollywood", 4: "LAX", 5: "Culver City",
         6: "Downtown LA", 7: "Playa del Rey", 8: "Mid-City", 9: "Hollywood", 10: "Pasadena"}
OPERATOR = {"Waymo": "Operator 1", "Tesla": "Operator 2"}      # neutral names in tables and figures
SCEN_LABEL = {"ordinary": "Ordinary weekday", "rain": "Rain day (1b)", "line_fault": "Line fault (9)",
              "planned": "Planned outage (11)", "med": "Major event day (10)", "psps": "PSPS (12)",
              "fire1": "Wildfire, 1 edge (13)", "fire3": "Wildfire, 3 edges + PSPS (14)",
              "flood100": "Flood, 100-yr (15)", "flood500": "Flood, 500-yr (16)",
              "quake": "Earthquake (18)", "stall": "AV fleet stall (7)"}

STYLE = {
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
    "font.family": "DejaVu Sans", "axes.titlelocation": "left", "mathtext.fontset": "dejavusans",
}
plt.rcParams.update(STYLE)


def _rates():
    from grid_layer.feeder import Feeder
    from .scenarios import build_scenarios
    sc = build_scenarios(Feeder())
    return {k: (s.rate_per_yr, s.days, s.label, s.rows, s.basis) for k, s in sc.items()}


def _note(fig, text, y=0.01):
    fig.text(0.01, y, text, fontsize=8, color=MUTED, ha="left", va="bottom")


def _hgrid(ax):
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def _vgrid(ax):
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


# ============================================================ analysis
def paired(df, metric, cfg, ref, scen, variant="main"):
    a = df[(df.config == cfg) & (df.scenario == scen) & (df.variant == variant)].set_index("seed")[metric]
    b = df[(df.config == ref) & (df.scenario == scen) & (df.variant == variant)].set_index("seed")[metric]
    d = (a - b).dropna()
    return d.mean(), (d.std(ddof=1) / np.sqrt(len(d)) if len(d) > 1 else 0.0), len(d)


def annualize(df, metric, cfg, ref, rates, scens, variant="main"):
    """Annual-weighted mean of cfg and its paired difference vs ref, with a standard error."""
    m_ord = df[(df.config == cfg) & (df.scenario == "ordinary")][metric].mean()
    d_ord, se_ord, _ = paired(df, metric, cfg, ref, "ordinary")
    w_tot = sum(rates[s][0] * rates[s][1] for s in scens) / 365.0
    level, diff, var = m_ord, d_ord * (1 - w_tot), (se_ord * (1 - w_tot)) ** 2
    for s in scens:
        w = rates[s][0] * rates[s][1] / 365.0
        sub = df[(df.config == cfg) & (df.scenario == s) & (df.variant == variant)]
        if sub.empty:
            continue
        level += w * (sub[metric].mean() - m_ord)
        d, se, _ = paired(df, metric, cfg, ref, s, variant)
        diff += w * d
        var += (w * se) ** 2
    return level, diff, np.sqrt(var)


METRICS = (("on_time", "all_on_time_pct"), ("wait", "all_rider_wait"), ("human_delay", "human_delay_per_trip"))


def placement_tables(df, rates):
    df = df[df.variant == "main"]
    scens = [s for s in rates if s in set(df.scenario)]
    cfgs = ["base"] + [f"+{c}" for c in C.CANDIDATE_SITES]
    rows, ann = [], []
    for cfg in cfgs:
        for scen in ["ordinary"] + scens:
            sub = df[(df.config == cfg) & (df.scenario == scen)]
            r = dict(config=cfg, scenario=scen, n=len(sub))
            for k, col in METRICS:
                r[k] = sub[col].mean()
                r[f"d_{k}"], r[f"se_d_{k}"], _ = paired(df, col, cfg, "base", scen)
            r.update({k: sub[k].mean() for k in ("all_never_pct", "all_wait_uncapped", "depot_dark_h", "dark_signal_node_h",
                                                 "charge_queue_min", "ra_requests", "ra_long_stops", "suspended_h")})
            rows.append(r)
        r = dict(config=cfg, site=NAMES[int(cfg[1:])] if cfg != "base" else "(none)")
        for k, col in METRICS:
            r[k], r[f"d_{k}"], r[f"se_{k}"] = annualize(df, col, cfg, "base", rates, scens)
        ann.append(r)
    return pd.DataFrame(rows), pd.DataFrame(ann)


def head_to_head(df, rates, a="+6", b="+9"):
    """Difference between two layouts over a year, paired by day."""
    df = df[df.variant == "main"]
    scens = [s for s in rates if s in set(df.scenario)]
    return {k: annualize(df, col, a, b, rates, scens)[1:] for k, col in METRICS}


def fleet_tables(df, rates):
    scens = [s for s in rates if s in set(df.scenario)]
    out = []
    for nt in sorted(df.tesla_n.unique()):
        ref = f"T{nt}:shared_existing"
        for cfg in sorted(df[df.tesla_n == nt].config.unique()):
            r = df[df.config == cfg].iloc[0]
            ns = "" if pd.isna(r["new_site"]) or r["new_site"] == "" else str(int(float(r["new_site"])))
            row = dict(tesla_n=nt, config=cfg, mode=r["mode"], new_site=ns)
            for co in ("all", "Waymo", "Tesla"):
                for k, m in (("on_time", "on_time_pct"), ("wait", "rider_wait")):
                    lv, d, se = annualize(df, f"{co}_{m}", cfg, ref, rates, scens)
                    row[f"{co}_{k}"], row[f"d_{co}_{k}"], row[f"se_{co}_{k}"] = lv, d, se
            out.append(row)
    return pd.DataFrame(out)


def shared_minus_exclusive(df, rates):
    """Shared minus exclusive depots, same new site, same fleet: the comparison the paper makes."""
    scens = [s for s in rates if s in set(df.scenario)]
    out = []
    for nt in sorted(df.tesla_n.unique()):
        for c in C.CANDIDATE_SITES:
            row = dict(tesla_n=nt, new_site=c)
            for co in ("all", "Waymo", "Tesla"):
                _, d, se = annualize(df, f"{co}_on_time_pct", f"T{nt}:universal+{c}", f"T{nt}:exclusive+{c}", rates, scens)
                row[f"{co}_pp"], row[f"{co}_lo"], row[f"{co}_hi"] = d, d - 1.96 * se, d + 1.96 * se
            out.append(row)
    return pd.DataFrame(out)


def signal_range(df):
    """Drivers' delay added by dark signals, % of the same day with working signals, existing depots. The arterial factor
    runs over the range in the literature (config.SIGNAL_ART_RANGE)."""
    d = df[df.config == "base"]
    rows = []
    for s in ["line_fault", "planned", "med", "psps", "fire3", "flood100", "flood500", "quake"]:
        g = {v: x.set_index("seed").human_delay_per_trip for v, x in d[d.scenario == s].groupby("variant")}
        off = g["signals_off"]
        r = dict(scenario=s, days=len(off), dark_node_h=d[(d.scenario == s) & (d.variant == "main")].dark_signal_node_h.mean())
        for f, v in ((0.2, "art0.2"), (0.3, "art0.3"), (0.4, "main")):
            r[f"pct_{f}"] = 100 * (g[v].mean() / off.mean() - 1)
            i = np.random.default_rng(0).integers(len(off), size=(2000, len(off)))
            b = 100 * (g[v].loc[off.index].to_numpy()[i].mean(1) / off.to_numpy()[i].mean(1) - 1)
            r[f"lo_{f}"], r[f"hi_{f}"] = np.percentile(b, [2.5, 97.5])
        rows.append(r)
    return pd.DataFrame(rows)


def shapley(df):
    """Share of the harm on hazard days that goes through each grid route: P power at depots, R road capacity at dark
    signals, A AVs stopped at dark signals. Average over the 6 orders in which the routes can be switched on."""
    from itertools import permutations
    rows = []
    for s in ("med", "psps", "fire3", "quake"):
        for k, col in (("on_time", "all_on_time_pct"), ("human_delay", "human_delay_per_trip")):
            g = {v: x.set_index("seed")[col] for v, x in df[(df.scenario == s) & (df.variant != "main")].groupby("variant")}
            f = lambda on: g["".join(c + str(int(c in on)) for c in "PRA")]
            part = {c: 0 for c in "PRA"}
            for o in permutations("PRA"):
                for i, c in enumerate(o):
                    part[c] = part[c] + (f(o[:i + 1]) - f(o[:i])) / 6
            r = dict(scenario=s, metric=k, without_grid=f("").mean(), full_model=f("PRA").mean())
            for c in "PRA":
                r[c], r["se_" + c] = part[c].mean(), part[c].std(ddof=1) / np.sqrt(len(part[c]))
            rows.append(r)
    return pd.DataFrame(rows)


def mapping_table(df, main, rates):
    """Yearly on-time gain of every 5th depot under each random node -> bus mapping. Scenarios without a grid outage do not
    depend on the mapping, so they come from the main runs."""
    m = main[main.variant == "main"]
    keep = m[~m.scenario.isin(df.scenario.unique())]
    out = []
    for name, d in [("model", m)] + [(f"random {i + 1}", x) for i, x in enumerate(_split_maps(df))]:
        x = d if name == "model" else pd.concat([keep, d])
        scens = [s for s in rates if s in set(x.scenario)]
        out.append(dict(mapping=name, **{NAMES[c]: annualize(x, "all_on_time_pct", f"+{c}", "base", rates, scens)[1]
                                         for c in C.CANDIDATE_SITES}))
    return pd.DataFrame(out)


def _split_maps(df):
    return [x.drop(columns="map") for _, x in df.groupby("map")]


# ============================================================ figures
def fig_network(path):
    from av_traffic_sim_tod import COORDS, EDGES
    fig, ax = plt.subplots(figsize=(9.5, 6.6))
    xy = {n: (lon, lat) for n, (lat, lon) in COORDS.items()}
    wui_nodes, flood_nodes = {1, 10}, {5, 7}
    for n in wui_nodes:
        ax.scatter(*xy[n], s=2600, color=ORANGE, alpha=0.10, lw=0, zorder=1)
    for n in flood_nodes:
        ax.scatter(*xy[n], s=2600, color=BLUE, alpha=0.10, lw=0, zorder=1)
    wui_e = {tuple(sorted(e)) for e in C.WUI_EDGES}
    fl_e = {tuple(sorted(e)) for e in C.FLOOD500_EDGES}
    for u, v, cls in EDGES:
        (x1, y1), (x2, y2) = xy[u], xy[v]
        e = tuple(sorted((u, v)))
        col = ORANGE if e in wui_e else BLUE if e in fl_e else "#9a9994"
        ax.plot([x1, x2], [y1, y2], color=col, lw=3.2 if cls == "fwy" else 1.4,
                solid_capstyle="round", zorder=2, alpha=0.9)
    off = {3: (-0.012, 0.0075, "right"), 9: (0.012, 0.0075, "left"), 10: (-0.01, 0.0075, "center")}
    for n, (x, y) in xy.items():
        if n in C.EXISTING_DEPOTS:
            ax.scatter(x, y, s=170, marker="s", color=INK, edgecolor=SURF, lw=2, zorder=4)
        else:
            ax.scatter(x, y, s=170, marker="o", color=SURF, edgecolor=INK, lw=2, zorder=4)
        dy = 0.0075
        ox, oy, ha = off.get(n, (0.0, dy, "center"))
        ax.text(x + ox, y + oy, f"{n} {NAMES[n]}", ha=ha, va="bottom", fontsize=9, color=INK, zorder=5,
                bbox=dict(fc=SURF, ec="none", pad=0.6, alpha=0.85))
        ax.text(x, y - dy, f"bus {C.NODE_BUS[n]}", ha="center", va="top", fontsize=7.5, color=MUTED, zorder=5)
    ax.set_aspect(1.2)
    ax.margins(0.09)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    h = [plt.Line2D([], [], marker="s", ls="", color=INK, ms=9, label="Existing depot"),
         plt.Line2D([], [], marker="o", ls="", mfc=SURF, mec=INK, mew=2, ms=9, label="Candidate site"),
         plt.Line2D([], [], color="#9a9994", lw=3.2, label="Freeway edge"),
         plt.Line2D([], [], color="#9a9994", lw=1.4, label="Arterial edge"),
         plt.Line2D([], [], color=ORANGE, lw=3, label="WUI edge / WUI feeder zone"),
         plt.Line2D([], [], color=BLUE, lw=3, label="Floodplain edge / zone")]
    ax.legend(handles=h, loc="lower right", frameon=False, fontsize=8.5)
    ax.set_title("10-node network, depots and hazard zones")
    _note(fig, "Bus = IEEE 33-bus feeder bus that powers that node's depot and traffic signals (placeholder geography).")
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_placement_heatmap(cond, rates, path):
    scen = ["ordinary"] + [s for s in rates if s in set(cond.scenario)]
    cfgs = [f"+{c}" for c in C.CANDIDATE_SITES]
    get = lambda c, s, k: cond[(cond.config == c) & (cond.scenario == s)][k].iloc[0]
    M = np.array([[get(c, s, "d_on_time") for c in cfgs] for s in scen])
    Z = np.array([[abs(get(c, s, "d_on_time")) > 1.96 * get(c, s, "se_d_on_time") for c in cfgs] for s in scen])
    lim = np.nanmax(np.abs(M))
    fig, ax = plt.subplots(figsize=(10, 6.4))
    im = ax.imshow(M, cmap=DIVERGING.reversed(), vmin=-lim, vmax=lim, aspect="auto")
    for i in range(len(scen)):
        for j in range(len(cfgs)):
            v = M[i, j]
            ax.text(j, i, f"{v:+.1f}", ha="center", va="center", fontsize=9, fontweight="bold" if Z[i, j] else "normal",
                    color="white" if abs(v) > 0.6 * lim else INK)
    ax.set_xticks(range(len(cfgs)), [f"+{NAMES[int(c[1:])]}" for c in cfgs], fontsize=9)
    ax.set_yticks(range(len(scen)), [f"{SCEN_LABEL[s]}   [{get('base', s, 'on_time'):.0f}%]" for s in scen], fontsize=9)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-.5, len(cfgs)), minor=True)
    ax.set_yticks(np.arange(-.5, len(scen)), minor=True)
    ax.grid(which="minor", color=SURF, lw=2)
    cb = fig.colorbar(im, ax=ax, shrink=0.75, pad=0.02)
    cb.set_label("change in riders picked up within 20 min (percentage points)", color=INK2)
    cb.outline.set_visible(False)
    ax.set_title("Adding a 5th depot: change in riders picked up within 20 minutes")
    _note(fig, "Blue = more riders on time. [ ] = % on time with the existing 4 depots. Bold = 95% interval excludes 0.\n"
          f"Paired by day; {int(cond[cond.scenario == 'ordinary'].n.max())} ordinary days, "
          f"{int(cond[cond.scenario != 'ordinary'].n.max())} days per hazard scenario.", y=-0.04)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_placement_ranking(ann, path):
    a = ann[ann.config != "base"].sort_values("d_on_time", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.9), sharey=True, gridspec_kw=dict(wspace=0.08))
    y = np.arange(len(a))
    for ax, k, lab in ((axes[0], "on_time", "riders picked up within 20 min\n(percentage points; right of 0 = better)"),
                       (axes[1], "wait", "mean wait, capped at 20 min\n(minutes; left of 0 = better)")):
        v, e = a[f"d_{k}"].to_numpy(), 1.96 * a[f"se_{k}"].to_numpy()
        ax.errorbar(v, y, xerr=e, fmt="o", color=BLUE, ms=6, lw=1.4, capsize=3)
        for yi, x in zip(y, v):
            ax.text(x, yi - 0.2, f"{x:+.2f}", ha="center", va="bottom", fontsize=9, color=INK)
        ax.axvline(0, color=INK2, lw=1)
        ax.set_xlabel("change in " + lab)
        _vgrid(ax)
    axes[0].set_yticks(y, [f"+{s}" for s in a.site])
    axes[0].set_ylim(len(a) - 0.5, -0.7)
    fig.suptitle("Adding a 5th depot, whole year", x=0.01, ha="left", fontsize=13, fontweight="bold")
    _note(fig, "Annual weight: ordinary days + each hazard scenario x yearly rate x days of impact. Whiskers: 95% CI, paired by day.",
          y=-0.1)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_signals(t, path):
    """Without the 500-year flood: it cuts Playa del Rey off, and which trips then finish differs between the cases."""
    t = t[t.scenario != "flood500"].sort_values("pct_0.3", ascending=False)
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    y = np.arange(len(t))
    ax.hlines(y, t["pct_0.4"], t["pct_0.2"], color=ORANGE, lw=7, alpha=0.45)
    for f, mk in ((0.2, "s"), (0.3, "D"), (0.4, "o")):
        ax.plot(t[f"pct_{f}"], y, mk, color=ORANGE, ms=6, label=f"signals keep {100 * f:.0f}% of an arterial's capacity")
    for yi, (_, r) in zip(y, t.iterrows()):
        lo, hi = sorted((r["pct_0.4"], r["pct_0.2"]))
        ax.text(max(hi, 0) + 1.5, yi, f"{lo:+.0f} to {hi:+.0f}%", va="center", fontsize=9)
    ax.set_yticks(y, [f"{SCEN_LABEL[s]}, {h:.0f} node-h dark" for s, h in zip(t.scenario, t.dark_node_h)])
    ax.invert_yaxis()
    ax.set_xlim(min(t["pct_0.4"].min(), 0) - 1, t["pct_0.2"].max() * 1.25)
    ax.set_xlabel("drivers' delay added by dark signals (% of the same day with working signals)")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    _vgrid(ax)
    ax.set_title("Delay from dark signals, over the range in the literature")
    _note(fig, f"Existing 4 depots, {int(t.days.max())} days each, same days in every case. Includes AVs that stop at dark signals.", y=-0.04)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_fleets(se, path):
    """Shared minus exclusive depots, same new site."""
    sizes = sorted(se.tesla_n.unique())
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.3), sharey=True, gridspec_kw=dict(wspace=0.08))
    y = np.arange(len(C.CANDIDATE_SITES))
    for ax, co, title in zip(axes, ("all", "Waymo", "Tesla"), ("All riders", "Operator 1 (15 AVs)", "Operator 2 (5, 10 or 15 AVs)")):
        for k, (n, col, mk) in enumerate(zip(sizes, ("#a9c8ee", "#5598e7", "#184f95"), "sDo")):
            d = se[se.tesla_n == n].set_index("new_site").loc[list(C.CANDIDATE_SITES)]
            v = d[f"{co}_pp"].to_numpy()
            ax.errorbar(v, y + (k - 1) * 0.22, xerr=[v - d[f"{co}_lo"], d[f"{co}_hi"] - v], fmt=mk, color=col, ms=5, lw=1.2,
                        capsize=2, label=f"Operator 2 has {n} AVs")
        ax.axvline(0, color=INK2, lw=1)
        ax.set_title(title, fontsize=11)
        _vgrid(ax)
    axes[0].set_yticks(y, [f"new depot in {NAMES[c]}" for c in C.CANDIDATE_SITES])
    axes[0].invert_yaxis()
    axes[1].set_xlabel("riders picked up within 20 min: shared minus exclusive depots (percentage points; right of 0 = sharing is better)")
    axes[0].legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, -0.16), ncol=3)
    fig.suptitle("Two operators: opening every depot to both vs. keeping them separate", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", y=1.02)
    _note(fig, "Whole year (ordinary days, line faults, storms, PSPS, earthquakes). Whiskers: 95% CI, paired by day.", y=-0.17)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_resilience(t, cv, path):
    fig, axes = plt.subplots(2, 3, figsize=(12.5, 6.4), sharex=True, sharey=True, gridspec_kw=dict(wspace=0.08, hspace=0.32))
    sty = {"base": (INK2, "-", "existing 4 depots"), "+6": (BLUE, "--", "+ Downtown LA"), "+9": (ORANGE, ":", "+ Hollywood")}
    for ax, s in zip(axes.flat, ["line_fault", "med", "psps", "fire3", "quake", "stall"]):
        for c, (col, ls, lab) in sty.items():
            d = cv[(cv.scenario == s) & (cv.config == c)]
            ax.plot(d.hour, 100 * d.Q, color=col, ls=ls, lw=1.8, label=lab)
        r = t[(t.scenario == s) & (t.config == "base")].iloc[0]
        rec = "not back at 90% in 72 h" if r.recovery_h >= 72 else f"back at 90% after {r.recovery_h:.0f} h" if r.recovery_h else "never below 90%"
        ax.set_title(SCEN_LABEL[s], fontsize=11)
        ax.text(0.98, 0.05, f"{r.lost_service_h:.1f} h of service lost\n{rec}", transform=ax.transAxes, ha="right", fontsize=9)
        ax.axhline(90, color=MUTED, lw=0.8, ls=(0, (2, 2)))
        _hgrid(ax)
        ax.set_xticks(range(0, 73, 12))
        ax.set_xlim(0, 71)
    for ax in axes[:, 0]:
        ax.set_ylabel("riders on time (% of a normal day)")
    axes[1, 1].set_xlabel("hours since the event started")
    axes[0, 0].legend(frameon=False, fontsize=8.5, loc="lower left")
    axes[0, 0].set_ylim(0, 108)
    fig.suptitle("Service after an event, and how long it takes to come back", x=0.01, ha="left", fontsize=13, fontweight="bold")
    _note(fig, f"Riders picked up within 20 min as % of the same days without the event; mean of {int(t.events.max())} events, 3-hour average. "
          "Text: existing 4 depots.", y=0.0)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_av_check(path):
    d = np.genfromtxt(os.path.join(RES, "av_demand_check_hourly.csv"), delimiter=",", names=True)
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.plot(d["hour"], 100 * d["nhts_human_share"], color=ORANGE, lw=2, label="human drivers, LA (NHTS 2017)")
    ax.plot(d["hour"], 100 * d["nhts_av_share"], color=BLUE, lw=2, label="taxi + Uber/Lyft, US (NHTS 2017) = AV profile")
    ax.scatter(d["hour"], 100 * d["simulated_av_share"], s=28, color=BLUE, edgecolor=SURF, lw=1.5, zorder=3,
               label="AV requests the simulator generated (300 days)")
    ax.set_xticks(range(0, 24, 3), [f"{x:02d}:00" for x in range(0, 24, 3)])
    ax.set_ylabel("% of the day's trips")
    ax.set_ylim(0, 13)
    _hgrid(ax)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=2)
    ax.set_title("AV demand = ride-hail shape, scaled to 5% of VMT")
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


# ============================================================ markdown
def md_table(df, cols, fmt):
    head = "| " + " | ".join(c for c, _ in cols) + " |\n|" + "|".join("---" for _ in cols) + "|\n"
    body = ""
    for _, r in df.iterrows():
        body += "| " + " | ".join(fmt.get(k, "{}").format(r[k]) for _, k in cols) + " |\n"
    return head + body


def main():
    from . import model_diagram, traffic_metric as TM
    os.makedirs(FIG, exist_ok=True)
    rates = _rates()
    F, R = lambda x: os.path.join(FIG, x), lambda x: os.path.join(RES, x)
    plt.close(model_diagram.draw(F("fig1_architecture.png")))
    plt.rcParams.update(STYLE)
    fig_network(F("fig2_network.png"))
    fig_grid_n1(grid_n1_sites(), F("fig10_grid_n1_sites.png"))
    if os.path.exists(R("av_demand_check_hourly.csv")):
        fig_av_check(F("fig9_av_demand_check.png"))
    md = ["# Coupled simulation results\n", "On time = picked up within 20 minutes of the request. Waits are capped at 20 minutes, "
          "and a request that is never picked up counts as 20.\n", "## Scenario rates used for annual weighting\n",
          "| Scenario | Rows | Events / yr | Days per event | Basis |\n|---|---|---|---|---|"]
    for k, (r, d, lab, rows, basis) in rates.items():
        md.append(f"| {lab} | {rows} | {r:.4g} | {d:g} | {basis} |")

    df = pd.read_csv(R("placement_runs.csv"))
    cond, ann = placement_tables(df, rates)
    cond.to_csv(R("placement_by_scenario.csv"), index=False)
    ann.to_csv(R("placement_annual.csv"), index=False)
    fig_placement_heatmap(cond, rates, F("fig3_placement_heatmap.png"))
    fig_placement_ranking(ann, F("fig4_placement_ranking.png"))
    md.append("\n## 5th depot, whole year (one operator, 15 AVs, existing depots 1, 2, 4, 5)\n")
    md.append(md_table(ann.sort_values("d_on_time", ascending=False),
                       [("5th depot", "site"), ("On time, %", "on_time"), ("Change, points", "d_on_time"), ("SE", "se_on_time"),
                        ("Wait, min", "wait"), ("Change, min", "d_wait"), ("SE ", "se_wait")],
                       {k: "{:.2f}" for k in ("on_time", "se_on_time", "wait", "se_wait")} | {k: "{:+.2f}" for k in ("d_on_time", "d_wait")}))
    h = head_to_head(df, rates)
    md.append(f"Downtown minus Hollywood: {h['on_time'][0]:+.2f} ± {1.96 * h['on_time'][1]:.2f} points on time, "
              f"{h['wait'][0]:+.2f} ± {1.96 * h['wait'][1]:.2f} min of wait (95%).")
    b = cond[cond.config == "base"].assign(label=lambda x: x.scenario.map(SCEN_LABEL))
    md.append("\n## A day of each kind, existing 4 depots\n")
    md.append(md_table(b, [("Day", "label"), ("On time, %", "on_time"), ("Never picked up, %", "all_never_pct"), ("Wait, min", "wait"),
                           ("Drivers' delay, min/trip", "human_delay"), ("Dark node-hours", "dark_signal_node_h"),
                           ("AV stops of 2+ min", "ra_long_stops"), ("Hours suspended", "suspended_h")],
                       {k: "{:.1f}" for k in ("on_time", "all_never_pct", "wait", "human_delay", "dark_signal_node_h",
                                              "ra_long_stops", "suspended_h")}))
    md.append(TM.markdown(*TM.report()))
    plt.rcParams.update(STYLE)

    sg = signal_range(df)
    sg.round(2).to_csv(R("signal_range.csv"), index=False)
    fig_signals(sg, F("fig5_dark_signals.png"))
    md.append("\n## Delay added by dark signals, % (range of the arterial capacity factor)\n")
    md.append(md_table(sg.assign(label=sg.scenario.map(SCEN_LABEL)),
                       [("Day", "label"), ("factor 0.4 (model)", "pct_0.4"), ("0.3", "pct_0.3"), ("0.2", "pct_0.2")],
                       {f"pct_{f}": "{:+.0f}" for f in (0.2, 0.3, 0.4)}))
    if os.path.exists(R("resilience.csv")):
        t, cv = pd.read_csv(R("resilience.csv")), pd.read_csv(R("resilience_curves.csv"))
        fig_resilience(t, cv, F("fig21_resilience.png"))
        md.append("\n## Resilience: service lost in the 72 h after an event\n")
        md.append(md_table(t.assign(label=t.scenario.map(SCEN_LABEL), site=t.config.map(lambda c: "existing 4" if c == "base" else "+" + NAMES[int(c[1:])]),
                                    rec=t.recovery_h.map(lambda x: "> 72" if x >= 72 else str(x))),
                           [("Event", "label"), ("Depots", "site"), ("Service lost, h", "lost_service_h"), ("95% low", "lost_lo"),
                            ("95% high", "lost_hi"), ("Lowest point, %", "lowest_pct"), ("Back at 90% after, h", "rec")],
                           {k: "{:.1f}" for k in ("lost_service_h", "lost_lo", "lost_hi")} | {"lowest_pct": "{:.0f}"}))
    if os.path.exists(R("ablation_runs.csv")):
        sh = shapley(pd.read_csv(R("ablation_runs.csv")))
        sh.round(3).to_csv(R("ablation_shapley.csv"), index=False)
        md.append("\n## Which grid route does the harm? (Shapley shares, existing 4 depots)\n")
        md.append(md_table(sh.assign(label=sh.scenario.map(SCEN_LABEL), what=sh.metric.map({"on_time": "riders on time, points",
                                                                                            "human_delay": "drivers' delay, min/trip"})),
                           [("Day", "label"), ("Measure", "what"), ("Without grid outage", "without_grid"), ("Full model", "full_model"),
                            ("Depot power", "P"), ("Slower roads at dark signals", "R"), ("AVs stopped at dark signals", "A")],
                           {k: "{:.2f}" for k in ("without_grid", "full_model")} | {k: "{:+.2f}" for k in "PRA"}))
    if os.path.exists(R("ra_runs.csv")):
        ra = pd.read_csv(R("ra_runs.csv"))
        t = ra.groupby(["scenario", "variant", "config"]).agg(on_time=("all_on_time_pct", "mean"), suspended_h=("suspended_h", "mean")).reset_index()
        t.to_csv(R("ra_sensitivity.csv"), index=False)
        q = t[t.config == "base"].pivot(index="scenario", columns="variant", values="on_time").reset_index()
        q["label"] = q.scenario.map(SCEN_LABEL)
        md.append("\n## Remote assistance: riders on time (%) if agents need more or less time per request (existing 4 depots)\n")
        md.append(md_table(q, [("Day", "label"), ("AVs never ask", "x0"), ("half the time", "x0.5"), ("model", "x1"), ("double", "x2")],
                           {k: "{:.1f}" for k in ("x0", "x0.5", "x1", "x2")}))
    if os.path.exists(R("mapping_runs.csv")):
        mp = mapping_table(pd.read_csv(R("mapping_runs.csv")), df, rates)
        mp.round(3).to_csv(R("mapping_sensitivity.csv"), index=False)
        md.append("\n## Does the feeder mapping matter? Yearly change in riders on time (points) by 5th depot\n")
        cs = [NAMES[c] for c in C.CANDIDATE_SITES]
        md.append(md_table(mp, [("Node -> bus table", "mapping")] + [(c, c) for c in cs], {c: "{:+.2f}" for c in cs}))
    if os.path.exists(R("fleets_runs.csv")):
        fl = pd.read_csv(R("fleets_runs.csv"))
        ft, se = fleet_tables(fl, rates), shared_minus_exclusive(fl, rates)
        ft.to_csv(R("fleets_summary.csv"), index=False)
        se.round(3).to_csv(R("fleets_shared_minus_exclusive.csv"), index=False)
        fig_fleets(se, F("fig7_fleets_shared_vs_exclusive.png"))
        md.append("\n## Two operators, whole year: riders on time, %\n")
        md.append(md_table(ft.sort_values(["tesla_n", "all_on_time"], ascending=[True, False]),
                           [("Operator 2 AVs", "tesla_n"), ("Layout", "config"), ("All", "all_on_time"), ("Operator 1", "Waymo_on_time"),
                            ("Operator 2", "Tesla_on_time"), ("Mean wait, min", "all_wait")],
                           {k: "{:.2f}" for k in ("all_on_time", "Waymo_on_time", "Tesla_on_time", "all_wait")}))
    with open(R("summary.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("wrote results/summary.md and figures/")


# ============================================================ grid-only siting study
def grid_n1_sites(ports_list=(2, 4, 6)):
    """Every single-line outage (N-1) with the existing 4 depots + one candidate at a given size:
    how often is the candidate depot fully available, partially available (curtailed) or dark?
    Each outage is weighted by its share of routine failures (equal rate per line)."""
    from grid_layer.feeder import Feeder
    f = Feeder()
    rows = []
    for ports in ports_list:
        mw = ports * C.PORT_MW
        for c in C.CANDIDATE_SITES:
            built = set(C.EXISTING_DEPOTS) | {c}
            same = C.UTILITIES[C.NODE_UTILITY[c]]        # only this utility's depots share the feeder
            dem = {f"N{n}": (mw if n in built and n in same else 0.0) for n in C.NODE_BUS}
            full = part = dark = 0
            fr_sum = 0.0
            for ln in sorted(f.normal_lines):
                s = f.solve(lines_down={ln}, depot_demand=dem)
                x = s.depots[f"N{c}"]["deliverable_mw"] / mw
                fr_sum += x
                if x >= 0.999:
                    full += 1
                elif x <= 1e-6:
                    dark += 1
                else:
                    part += 1
            intact = f.solve(depot_demand=dem).depots[f"N{c}"]["deliverable_mw"] / mw
            n = len(f.normal_lines)
            rows.append(dict(ports=ports, depot_mw=mw, site=c, name=NAMES[c], bus=C.NODE_BUS[c],
                             intact_frac=intact, full=full / n, partial=part / n, dark=dark / n,
                             mean_frac=fr_sum / n))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "grid_n1_sites.csv"), index=False)
    return df


def fig_grid_n1(df, path):
    sizes = sorted(df.ports.unique())
    fig, axes = plt.subplots(1, len(sizes), figsize=(13.5, 4.2), sharey=True, gridspec_kw=dict(wspace=0.32))
    for ax, p in zip(axes, sizes):
        sub = df[df.ports == p].set_index("site").loc[list(C.CANDIDATE_SITES)]
        y = np.arange(len(sub))
        left = np.zeros(len(sub))
        for col, colr, lab in (("full", BLUE, "full power"), ("partial", YELLOW, "partial (curtailed)"),
                               ("dark", ORANGE, "dark")):
            v = sub[col].values * 100
            ax.barh(y, v, left=left, height=0.55, color=colr, label=lab, edgecolor=SURF, lw=2)
            left += v
        for yi, it in zip(y, sub.intact_frac.values):
            if it < 0.999:
                ax.text(101, yi, f"intact: {100 * it:.0f}%", va="center", fontsize=7.5, color=INK2)
        ax.set_yticks(y, [f"{NAMES[s]} (bus {C.NODE_BUS[s]})" for s in sub.index])
        ax.invert_yaxis()
        ax.set_xlim(0, 100)
        ax.set_xlabel("% of single-line outages")
        ax.set_title(f"{p} ports = {p * C.PORT_MW:.2f} MW", fontsize=10.5)
    axes[0].legend(frameon=False, fontsize=8.5, loc="upper left", bbox_to_anchor=(0, -0.18), ncol=3)
    fig.suptitle("Grid side of siting: the 5th depot's power under every single-line outage (N-1)",
                 x=0.01, ha="left", fontsize=12.5, fontweight="bold", y=1.04)
    _note(fig, "Existing 4 depots at the same size. Tie switching restores customers first; depots on borrowed "
          "capacity are curtailed first. 'intact' = power available with nothing failed.", y=-0.2)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
