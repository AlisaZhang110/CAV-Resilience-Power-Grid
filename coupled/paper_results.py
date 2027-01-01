"""
paper_results.py -- every result in the paper, computed from the run files in results/. Takes about a minute; runs no simulation.

    python -m coupled.paper_results          # -> results/paper_results.md and results/paper_figure_data.json (for paper_figures.py)

Congestion is the delay of human drivers compared with an ordinary weekday of fleet A with the four baseline depots, in % of that
weekday's delay ("points"). Table 3 and Figures 3 and 4 compare trip by trip; the rest uses the mean delay of all
finished trips, which is the same whenever all trips finish. Brackets: 95% bootstrap intervals over whole days (same days in every
condition); they depend on the random draws of the bootstrap, so they can differ slightly from the paper. The estimates do not.
"""
import json
import os
from itertools import permutations

import numpy as np
import pandas as pd

from . import experiments as X
from . import paper_scenarios as K
from .paper_checks import path

NB = 4000
NAME = dict(rain="Rain", fire1="Wildfire, one road", line_fault="Line fault", planned="Planned outage", med="Storm", psps="PSPS",
            fire3="Wildfire, three roads", flood100="Flood, 100-year", flood500="Flood, 500-year", quake="Earthquake, M >= 6.7",
            stall="Loss of connectivity", ordinary="Ordinary weekday")
SITE = {"+6": "Downtown", "+9": "Hollywood", "+8": "Mid-City", "+10": "Pasadena", "+3": "West Hollywood", "+7": "Playa del Rey"}
D, T = "human_delay_per_trip", "all_on_time_pct"
H24, H72 = range(24), range(72)


def read(name):
    return pd.read_csv(path(name))


def ci(x):
    return np.percentile(x, [2.5, 97.5], axis=-1)


def num(x, k=1):
    s = f"{x:.{k}f}"
    return s[1:] if float(s) == 0 and s[0] == "-" else s


def span(v, b, k=1, sign=False):
    lo, hi = ci(b)
    return f"{'+' if sign and v > 0 else ''}{num(v, k)} ({num(lo, k)} to {num(hi, k)})"


def draws(n, seed=0):
    return np.random.default_rng(seed).integers(n, size=(NB, n))


def by_seed(d, col):
    return d.sort_values("seed")[col].to_numpy(float)


def pct(x, ref, i=None):
    """% change of the mean of x against the mean of ref, for all days or for each bootstrap draw i."""
    return 100 * (x.mean() / ref.mean() - 1) if i is None else 100 * (x[i].mean(-1) / ref[i].mean(-1) - 1)


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows] + [""]


def smooth(x):
    k = np.ones(3)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "same") / np.convolve(np.ones_like(v), k, "same"), -1, x)


def split(val, keys):
    """Shapley values of val(set of paths that are on)."""
    out = {q: 0.0 for q in keys}
    orders = list(permutations(keys))
    for o in orders:
        on = frozenset()
        for q in o:
            out[q] = out[q] + (val(on | {q}) - val(on)) / len(orders)
            on |= {q}
    return out


def main():
    L = ["# Results of the paper", "", "Written by `python -m coupled.paper_results` from the run files in this folder. See REPLICATE.md.", ""]
    fig = {}
    w = K.weights()                                        # share of the year of each event
    w["ordinary"] = 1 - sum(w.values())
    S = read("sites")
    S["ex"], S["ref"] = S[[f"extra_{h:02d}" for h in H24]].sum(axis=1), S[[f"base_{h:02d}" for h in H24]].sum(axis=1)
    day0 = S[(S.config == "base") & (S.scenario == "ordinary")]
    B, BT = by_seed(day0, D), by_seed(day0, T)             # the weekday every result is compared with, seeds 0-39
    L += [f"Delay on the ordinary weekday: {B.mean():.2f} min per trip, so one point is {0.6 * B.mean():.1f} s per trip.", ""]

    # ---------------------------------------------------------------- traffic incidents
    I = read("incidents")
    none = by_seed(I[I.variant == "none"], D)
    i = draws(len(none))
    L += ["## Section 3.1: traffic incidents", ""]
    L += table(["Switched off", "Share of weekday delay, %"],
               [(lab, span(-pct(x, none), -pct(x, none, i))) for lab, x in
                ((lab, by_seed(I[I.variant == v], D)) for v, lab in (("all", "All incidents"), ("lane", "Blocked lanes and shoulders"), ("major", "Major incidents"),
                                                                    ("closure", "Closed freeway links"), ("av", "Incidents that involve AVs")))])

    # ---------------------------------------------------------------- Table 3
    Q = read("recovery")
    arr = {k: (by_seed(g, "ex"), by_seed(g, "ref")) for k, g in S.groupby(["config", "scenario"])}
    idx = {s: draws(len(arr["base", s][0]), 1) for s in X.SCEN_ORDER}
    matched = lambda c, s, i=None: 100 * (arr[c, s][0].sum() / arr[c, s][1].sum() if i is None else arr[c, s][0][i].sum(-1) / arr[c, s][1][i].sum(-1))
    rec, j = {}, draws(30, 2)
    for s, d in Q.groupby("scenario"):
        d = d.sort_values("seed")
        ex, ref = (d[[f"{k}_{h:02d}" for h in H72]].to_numpy(float) for k in ("ex", "ref"))
        curve = lambda e, r: 100 * smooth(e) / r.mean(-1, keepdims=True)
        gone = lambda c: np.where((c > 10).any(-1), 72 - np.argmax((c > 10)[..., ::-1], axis=-1), 0)
        bx, br = ex[j].sum(1), ref[j].sum(1)
        m, bc = curve(ex.sum(0), ref.sum(0)), curve(bx, br)
        rec[s] = dict(total=100 * ex.sum() / ref.sum(), boot=100 * bx.sum(-1) / br.sum(-1), gone=int(gone(m)), gone_ci=ci(gone(bc)), peak=m.max(), at=int(m.argmax()),
                      day3=100 * ex[:, 48:].sum() / ref[:, 48:].sum())
        fig.setdefault("recovery", {})[s] = [m.tolist(), *np.percentile(bc, [2.5, 97.5], axis=0).tolist()]
    L += ["## Table 3: scenario 1, change from an ordinary weekday", ""]
    out = []
    for s in ("rain", "fire1", "line_fault", "planned", "med", "psps", "fire3", "flood100", "flood500", "quake", "stall"):
        d, r = S[(S.config == "base") & (S.scenario == s)], rec.get(s)
        out.append((NAME[s], span(matched("base", s), matched("base", s, idx[s])), num(w[s] * matched('base', s), 2),
                    f"{100 * d.trips_unfinished.sum() / (d.trips_unfinished.sum() + d.trips_matched.sum()):.1f}",
                    span(r["total"], r["boot"]) if r else "-", ("> 72" if r["gone"] >= 72 else f"{r['gone']} ({r['gone_ci'][0]:.0f}-{r['gone_ci'][1]:.0f})") if r else "-", f"{d[T].mean():.1f}"))
    L += table(["Hazard", "Extra congestion that day, %", "Over a year, points", "Trips that cannot finish, %", "Extra congestion over 72 h, %", "Gone after, h", "Riders on time, %"], out)
    L += ["Figure 3 (recovery): " + "; ".join(f"{NAME[s]} peaks at {r['peak']:,.0f}% in hour {r['at']}, third day {num(r['day3'], 0)}%" for s, r in rec.items()) + ".", ""]
    for s in ("fire3", "flood500"):
        d = S[(S.config == "base") & (S.scenario == s)]
        L.append(f"{NAME[s]}, if each unfinished trip counted as an hour of delay: {100 * (d.ex.sum() + 60 * d.trips_unfinished.sum()) / d.ref.sum():.0f}%.")
    for s, days in (("quake", 1), ("fire3", 1.5)):
        L.append(f"{NAME[s]}, if the third day's extra delay lasted 30 days: {w[s] / days * rec[s]['day3'] * 30:.1f} points a year.")
    L.append("")

    # ---------------------------------------------------------------- Table 4
    Pt = read("paths")
    L += ["## Table 4: harm on the day, by cause", "", "The paper prints the storm and the earthquake; the other two are quoted in the text.", ""]
    out = []
    for s in ("med", "psps", "fire3", "quake"):
        for col, lab in ((D, "Delay, %"), (T, "Riders on time, points")):
            v = {k: by_seed(g, col) for k, g in Pt[Pt.scenario == s].groupby("variant")}       # P depot power, R slower roads, A stopped AVs
            b0 = (B if col == D else BT)[:20]
            f = lambda on, i=None: (pct if col == D else lambda x, r, i: (x - r).mean() if i is None else (x - r)[i].mean(-1))(
                v["".join(q + str(int(q in on)) for q in "PRA")], b0, i)
            i = draws(20, 3)
            m, bt = split(f, "PRA"), split(lambda on: f(on, i), "PRA")
            out.append((NAME[s], lab, span(f(""), f("", i)), *(span(m[q], bt[q]) for q in "RAP"), span(f("PRA"), f("PRA", i))))
    L += table(["Event", "Measure", "Closed roads", "A: dark signals", "B: stopped AVs", "C: depot power", "Total"], out)

    # ---------------------------------------------------------------- Table 5
    Z = read("storms")
    d0 = I[(I.variant == "none") & (I.seed < 60)]
    B60, T60, i = by_seed(d0, D), by_seed(d0, T), draws(60, 4)
    get = lambda c, v, col: by_seed(Z[(Z.config == c) & (Z.variant == v)], col)
    main_d, main_t = get("main", "A1B1", D), get("main", "A1B1", T)
    L += ["## Table 5: the same 60 storms under other assumptions", ""]
    out = []
    for c, lab in (("main", "Main model (23%, 4.1 min)"), ("help 11.5%, 8.2 min", "Help rate 11.5%, 8.2 min"), ("help 46%, 2.05 min", "Help rate 46%, 2.05 min"),
                   ("help 11.5%, 4.1 min", "Help rate 11.5%, 4.1 min"), ("help 46%, 4.1 min", "Help rate 46%, 4.1 min"), ("no battery", "No signal has a battery"),
                   ("all battery", "Every signal has a battery"), ("agent time halved", "Agent time halved"), ("agent time doubled", "Agent time doubled"),
                   ("never suspended", "Service never suspended")):
        x, t = get(c, "A1B1", D), get(c, "A1B1", T)
        ab, gap = ("-", "-"), "-"
        if len(get(c, "A0B1", D)):
            val = lambda on, k=None: pct(get(c if "B" in on else "any", f"A{int('A' in on)}B{int('B' in on)}", D), B60, k)
            m, bt = split(val, "AB"), split(lambda on: val(on, i), "AB")
            ab, gap = (num(m["A"], 0), num(m["B"], 0)), span(m["A"] - m["B"], bt["A"] - bt["B"], 0)
        dd, tt = ("-", "-") if c == "main" else (span(pct(x, B60) - pct(main_d, B60), pct(x, B60, i) - pct(main_d, B60, i), 0), span((t - main_t).mean(), (t - main_t)[i].mean(-1), 0))
        out.append((lab, num(pct(x, B60), 0), dd, *ab, gap, num((t - T60).mean(), 1), tt))
    L += table(["Assumption", "Delay, %", "Difference", "A", "B", "A minus B (not in the paper)", "On time, points", "Difference"], out)

    # ---------------------------------------------------------------- scenario 2, Figure 4
    yearly = lambda c, k=None: sum(w[s] * matched(c, s, None if k is None else idx[s]) for s in w)
    eff = lambda a, b="base": (yearly(a) - yearly(b), yearly(a, 1) - yearly(b, 1))
    wk = {k: v for k, v in w.items() if k != "ordinary"}
    L += ["## Figure 4: scenario 2, a fifth depot", ""]
    out = []
    for c, lab in SITE.items():
        v, b = eff(c)
        fig.setdefault("sites", {})[lab] = [v, *ci(b).tolist()]
        g = K.annual(K.paired(S, "config", c, "base", T), T, wk)
        out.append((lab, span(v, b, 2), f"{g[0]:+.2f} ± {g[1]:.2f}"))
    L += table(["Fifth depot", "Yearly congestion, points", "Riders on time, points"], out)
    for a, b in (("+8", "+10"), ("+8", "+3")):
        L.append(f"{SITE[a]} minus {SITE[b]}: {span(*eff(a, b), 2)} points.")
    for a in ("+6", "+9"):
        g = K.annual(K.paired(S, "config", a, "+8", T), T, wk)
        L.append(f"Riders on time, {SITE[a]} minus Mid-City: {g[0]:+.2f} ± {g[1]:.2f} points.")
    L.append("")
    M = read("demand")
    m0, i = by_seed(M[M.config == "base"], D), draws(40, 5)
    L += ["Ordinary days if Downtown and LAX draw three times as many trips:", ""]
    L += table(["Fifth depot", "Congestion, %"], [(lab, span(pct(x, m0), pct(x, m0, i), 2)) for lab, x in ((lab, by_seed(M[M.config == c], D)) for c, lab in SITE.items())])

    # ---------------------------------------------------------------- scenario 3, Table 6
    F, rule = read("fleets"), {"own": "Own depots", "newcomers": "Newcomers share", "all": "All share"}
    Fm = F[F.variant == "main"]
    fa = {k: by_seed(g, D) for k, g in Fm.groupby(["config", "scenario"])}
    fi = {s: draws(len(fa["A+B:own", s]), 6) for s in w}
    fp = lambda c, k=None: sum(w[s] * pct(fa[c, s], B[:len(fa[c, s])], None if k is None else fi[s]) for s in w)
    L += ["## Table 6: scenario 3, depot sharing", "", f"Fleet A alone with four depots: {yearly('base'):.1f} points a year above the ordinary weekday.", ""]
    out = []
    for st, r, _, _ in K.layouts():
        c, own = f"{st}:{r}", f"{st}:own"
        z = Fm[Fm.config == c]
        cell = lambda co: "-" if f"{co}_on_time_pct" not in z or z[f"{co}_on_time_pct"].isna().all() else num(K.annual(z, f"{co}_on_time_pct", wk)[0])
        gain = lambda co: "-" if cell(co) == "-" or r == "own" else "{:+.2f} ± {:.2f}".format(*K.annual(K.paired(Fm, "config", c, own, f"{co}_on_time_pct"), f"{co}_on_time_pct", wk))
        out.append((st, rule[r], num(fp(c)), "-" if r == "own" else span(fp(c) - fp(own), fp(c, 1) - fp(own, 1)), *(cell(co) for co in ("all", "Waymo", "B", "C")), *(gain(co) for co in ("Waymo", "B", "C"))))
    L += table(["Fleets", "Rule", "Congestion, points", "Against own depots", "On time, %", "A", "B", "C", "A: gain", "B: gain", "C: gain"], out)

    V, N, i = read("sharing"), read("fine"), draws(40, 7)
    lean = F[(F.variant == "lean") & (F.scenario == "ordinary")]
    sets = {"Own demand, 30 chargers": (Fm[Fm.scenario == "ordinary"], B), "Fixed total demand": (V[V.variant == "fixed demand"], B),
            "20 chargers per depot": (lean, B[:20]), "1 model AV = 5 real ones": (N, by_seed(N[N.config == "base"], D))}
    L += ["Ordinary days, congestion in points:", ""]
    out = []
    for lab, (d, ref) in sets.items():
        k = draws(len(ref), 7)
        for st, r, _, _ in K.layouts():
            x, o = by_seed(d[d.config == f"{st}:{r}"], D), by_seed(d[d.config == f"{st}:own"], D)
            if len(x):
                out.append((lab, st, rule[r], num(pct(x, ref)), "-" if r == "own" else span(pct(x, ref) - pct(o, ref), pct(x, ref, k) - pct(o, ref, k), 2)))
    L += table(["Test", "Fleets", "Rule", "Above the weekday of fleet A", "Against own depots"], out)
    L += ["Sharing or building, ordinary days:", ""]
    out = []
    for st in ("A+B", "A+B+C"):
        a, b = Fm[(Fm.config == f"{st}:all") & (Fm.scenario == "ordinary")], V[V.config == f"{st}:own, 7th depot"]
        x, y, t = by_seed(a, D), by_seed(b, D), by_seed(a, T) - by_seed(b, T)
        v = pct(x, B) - pct(y, B)
        out.append((st, span(v, pct(x, B, i) - pct(y, B, i), 1), f"{0.6 * B.mean() * abs(v):.1f}", f"{t.mean():+.1f} ({t.mean() - 1.96 * t.std(ddof=1) / 40 ** .5:.1f} to {t.mean() + 1.96 * t.std(ddof=1) / 40 ** .5:.1f})"))
    L += table(["Fleets", "All share minus a 7th depot for B, points", "Seconds per trip", "Riders on time, points"], out)
    c = {r: N[N.config == f"A+B+C:{r}"].sort_values("seed").C_on_time_pct.to_numpy() for r in rule}
    L += ["Fleet C with 1 model AV = 5 real ones, riders on time: " + ", ".join(f"{rule[r].lower()} {v.mean():.0f}%" for r, v in c.items()) + "; gain over own depots: "
          + ", ".join(f"{rule[r].lower()} {(c[r] - c['own']).mean():+.1f} ± {1.96 * (c[r] - c['own']).std(ddof=1) / 20 ** .5:.1f}" for r in ("newcomers", "all")) + ".", ""]

    # ---------------------------------------------------------------- limits
    G, E = read("cap"), read("bigdepot")
    L += ["## Section 4: limits", ""]
    for v in ("cap 6", "cap 12"):
        m = G[G.variant == v].groupby("scenario")[D].mean()
        L.append(f"Travel time capped at {v[4:]} times free flow: earthquake {100 * (m['quake'] / m['ordinary'] - 1):.0f}%, storm {100 * (m['med'] / m['ordinary'] - 1):.0f}%.")
    e = E[E.scenario == "med"]
    t = by_seed(e[e.variant == "grid"], T) - by_seed(e[e.variant == "always on"], T)
    L += [f"Depots three times as large on the feeder: lost depot power changes riders on time in storms by {span(t.mean(), t[i].mean(-1), 1, True)} points.", ""]

    with open(os.path.join(X.RES, "paper_results.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    with open(os.path.join(X.RES, "paper_figure_data.json"), "w") as fh:
        json.dump(fig, fh)
    print("\n".join(L))


if __name__ == "__main__":
    main()
