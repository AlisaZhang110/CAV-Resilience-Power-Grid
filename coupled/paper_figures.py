"""
paper_figures.py -- Figures 1 to 4 of the paper, one column wide (70.5 mm), 600 dpi.

    python -m coupled.paper_results          # first: computes the data of Figures 3 and 4
    python -m coupled.paper_figures          # -> figures/paper_fig1_map.png ... paper_fig4_sites.png

Coastline and roads of Figure 1: Natural Earth (public domain), clipped to data/external/la_map.json.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Polygon

from . import config as C
from . import experiments as X
from av_traffic_sim_tod import COORDS, EDGES

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
BLUE, RED, GREY, BAR = "#1f4e9c", "#c8281e", "0.35", "#7fa3cf"
W = 2.78                                                    # inches: one column of the ESREL template
S = 7.2                                                     # smallest type, points
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"], "font.size": 8, "axes.labelsize": 8,
    "xtick.labelsize": S, "ytick.labelsize": S, "legend.fontsize": S, "xtick.direction": "in", "ytick.direction": "in", "axes.linewidth": .7,
    "xtick.major.width": .6, "ytick.major.width": .6, "legend.fancybox": False, "legend.edgecolor": "k", "legend.framealpha": 1, "hatch.linewidth": .5})


def save(f, name):
    p = os.path.join(FIG, f"paper_{name}.png")
    f.savefig(p, dpi=600)
    plt.close(f)
    print(p)


def boxed(legend):
    legend.get_frame().set_linewidth(.5)


def fig1():
    with open(os.path.join(C.ROOT, "data", "external", "la_map.json")) as fh:
        geo = json.load(fh)
    names = {1: "Santa Monica", 2: "Sawtelle", 3: "West Hollywood", 4: "LAX", 5: "Culver City", 6: "Downtown", 7: "Playa del Rey", 8: "Mid-City", 9: "Hollywood", 10: "Pasadena"}
    label = {1: (-5, -8, "center"), 2: (-4, 6, "right"), 3: (1, 8, "right"), 4: (5, -5, "left"), 5: (4, -9, "left"), 6: (6, -3, "left"), 7: (-5, -3, "right"),
             8: (5, -7, "left"), 9: (-3, 9, "left"), 10: (-3, 7, "center")}
    f, ax = plt.subplots(figsize=(W, 2.5))
    f.subplots_adjust(.085, .27, .985, .985)
    ax.set_facecolor("#dbe8f2")
    co = geo["coast"]
    ax.add_patch(Polygon(co + [[-116, 33], [-116, 36], [-121, 36], [-121, co[0][1]]], closed=True, fc="#f4f2ec", ec="0.35", lw=.6, zorder=.5))
    for r in geo["roads"]:
        q = np.array(r["points"])
        ax.plot(q[:, 0], q[:, 1], color="0.62" if r["freeway"] else "0.8", lw=.9 if r["freeway"] else .5, zorder=1, solid_capstyle="round")
    link = {"fwy": dict(lw=1.5, ls="-"), "art": dict(lw=.9, ls=(0, (3, 1.5)))}
    for u, v, cls in EDGES:
        (a0, o0), (a1, o1) = COORDS[u], COORDS[v]
        ax.plot([o0, o1], [a0, a1], color=BLUE, zorder=2, **link[cls])
    mark = lambda depot: dict(marker="s" if depot else "o", ms=5, mfc=RED if depot else "white", mec="k", mew=.7)
    for n, (la, lo) in COORDS.items():
        ax.plot(lo, la, zorder=4, **mark(n in X.BASE))
        dx, dy, ha = label[n]
        ax.annotate(names[n], (lo, la), (dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=S, zorder=5,
                    path_effects=[pe.withStroke(linewidth=1.6, foreground="white")])
    k = np.cos(np.radians(34.04))
    ax.set(xlim=(-118.60, -118.05), ylim=(33.88, 34.215), aspect=1 / k)
    ax.set_xticks([-118.5, -118.3, -118.1], ["118.5°W", "118.3°W", "118.1°W"])
    ax.set_yticks([33.9, 34.0, 34.1], ["33.9°N", "34.0°N", "34.1°N"], rotation=90, va="center")
    x, y, d = -118.58, 33.902, 5 * 1.609344 / (111.32 * k)
    ax.plot([x, x + d], [y, y], color="k", lw=1.2, zorder=5)
    for q in (x, x + d):
        ax.plot([q, q], [y - .003, y + .003], color="k", lw=.7)
    ax.text(x + d / 2, y + .005, "5 mi", ha="center", va="bottom", fontsize=S)
    ax.annotate("N", (-118.572, 34.2), (-118.572, 34.155), ha="center", va="center", arrowprops=dict(arrowstyle="-|>", lw=.8, color="k", shrinkA=1))
    boxed(f.legend(handles=[Line2D([], [], ls="", label="Baseline depot", **mark(True)), Line2D([], [], ls="", label="Candidate site", **mark(False)),
                            Line2D([], [], color="0.62", lw=.9, label="Main road"), Line2D([], [], color=BLUE, label="Freeway link (model)", **link["fwy"]),
                            Line2D([], [], color=BLUE, label="Arterial link (model)", **link["art"])],
                   loc="lower center", ncols=2, handlelength=1.8, columnspacing=1.2, handletextpad=.5, borderpad=.35, labelspacing=.25, bbox_to_anchor=(.5, 0)))
    save(f, "fig1_map")


def fig2():
    h = 3.5
    f = plt.figure(figsize=(W, h))
    ax = f.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, W), ylim=(0, h))
    ax.axis("off")
    x, w = 1.47, 1.9
    steps = [(3.35, .25, "Draw the hazards of the day", True), (2.9, .36, "Solve the power grid:\noutage, tie switches, power flow", False),
             (2.43, .25, "Find dark signals and depot power", False), (1.95, .36, "Update road capacity\n(A: dark signals slow roads)", False),
             (1.46, .36, "Answer help requests\n(B: AVs stop at dark signals)", False), (.97, .36, "Move vehicles, charge AVs\n(C: depot power), dispatch", False),
             (.56, .26, "Day over?", None), (.155, .25, "Drivers’ delay, recovery, riders on time", True)]
    line = dict(lw=.8, color="k")

    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", shrinkA=0, shrinkB=0, mutation_scale=7, **line))
    for k, (y, ht, text, end) in enumerate(steps):
        if end is None:
            ax.add_patch(Polygon([(x - .55, y), (x, y + ht / 2), (x + .55, y), (x, y - ht / 2)], closed=True, fc="#fdf1cf", ec="k", lw=.7))
        else:
            wd = 2.2 if k == len(steps) - 1 else w
            ax.add_patch(FancyBboxPatch((x - wd / 2 + .04, y - ht / 2 + .04), wd - .08, ht - .08, fc="#e3eedc" if end else "#e1eaf5", ec="k", lw=.7,
                                        boxstyle=f"round,pad=.04,rounding_size={.1 if end else .001}"))
        ax.text(x, y, text, ha="center", va="center", fontsize=7.5, linespacing=1.05)
        if k:
            arrow((x, steps[k - 1][0] - steps[k - 1][1] / 2), (x, y + ht / 2))
    ax.plot([x - .55, .27, .27], [.56, .56, 1.95], solid_joinstyle="miter", **line)
    arrow((.27, 1.95), (x - w / 2, 1.95))
    ax.text(x + .05, .355, "Yes", fontsize=S, va="center")
    ax.text(x - .6, .57, "No", fontsize=S, ha="right", va="bottom")
    ax.text(.19, 1.25, "Next minute", rotation=90, fontsize=S, ha="center", va="center")
    save(f, "fig2_model")


def fig3(data):
    f, axs = plt.subplots(2, 1, figsize=(W, 3.3), sharex=True)
    f.subplots_adjust(.19, .105, .975, .985, hspace=.1)
    look = ((RED, "-", "o"), (BLUE, "--", "s"), (GREY, ":", "^"))
    panels = (("(a)", 260, 50, (("med", "Storm"), ("psps", "PSPS"), ("line_fault", "Line fault"))),
              ("(b)", 2700, 500, (("quake", "Earthquake"), ("fire3", "Wildfire, three roads"), ("stall", "Loss of connectivity"))))
    for ax, (tag, top, step, events) in zip(axs, panels):
        for (k, name), (c, ls, m) in zip(events, look):
            y, lo, hi = np.array(data[k])
            ax.fill_between(range(72), lo, hi, color=c, alpha=.15, lw=0)
            ax.plot(range(72), y, color=c, ls=ls, lw=1, marker=m, ms=2.8, mfc="white", mew=.7, markevery=(2, 6), label=name)
        t = range(0, top, step)
        ax.set(xlim=(0, 72), ylim=(-.06 * top, top))
        ax.set_xticks(range(0, 73, 12))
        ax.set_yticks(t, [f"{v:,}" for v in t])
        ax.grid(ls=":", lw=.4, color="0.75")
        ax.set_axisbelow(True)
        boxed(ax.legend(loc="upper right", handlelength=2.4, borderpad=.35, labelspacing=.25, handletextpad=.5))
        ax.text(.025, .965, tag, transform=ax.transAxes, va="top")
    axs[1].set_xlabel("Time after the event (h)")
    f.supylabel("Extra delay (% of a normal hour)", fontsize=8, x=.005)
    save(f, "fig3_recovery")


def fig4(data):
    f, ax = plt.subplots(figsize=(W, 2.05))
    f.subplots_adjust(.2, .275, .985, .975)
    v = np.array(list(data.values()))
    y = -v[:, 0]
    ax.bar(range(len(y)), y, .6, color=BAR, ec="k", lw=.6, yerr=[y + v[:, 2], -v[:, 1] - y], error_kw=dict(lw=.8, capsize=2.5, capthick=.8))
    ax.axhline(0, color="k", lw=.6)
    ax.set_xticks(range(len(y)), list(data), rotation=30, ha="right", rotation_mode="anchor")
    ax.set_ylabel("Cut in yearly congestion\n(points)", labelpad=2)
    ax.set(ylim=(-.15, 1), yticks=[0, .2, .4, .6, .8, 1])
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", ls=":", lw=.4, color="0.75")
    ax.set_axisbelow(True)
    save(f, "fig4_sites")


if __name__ == "__main__":
    with open(os.path.join(X.RES, "paper_figure_data.json")) as fh:
        d = json.load(fh)
    fig1()
    fig2()
    fig3(d["recovery"])
    fig4(d["sites"])
