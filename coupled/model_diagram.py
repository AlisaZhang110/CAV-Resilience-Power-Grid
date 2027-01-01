"""
model_diagram.py -- the model on one page, for the paper (ESREL full width, 146 mm; grayscale; type of 8 pt or more).

    python -m coupled.model_diagram        # -> figures/fig1_architecture.png

Numbers are read from config.py, so the diagram cannot disagree with the code.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

from . import config as C  # noqa: E402
from av_traffic_sim_tod import Params  # noqa: E402

W, H = 146.0, 146.0                       # mm
INK, LINE, PANEL, HEAD = "#000000", "#333333", "#efefef", "#d2d2d2"
FS = 8.2


def draw(path):
    plt.rcdefaults()                       # the same picture whoever calls it
    plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "Tinos", "DejaVu Serif"],
                         "mathtext.fontset": "stix", "savefig.bbox": "standard"})
    P = Params()
    fig = plt.figure(figsize=(W / 25.4, H / 25.4), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")

    boxed = []

    def panel(x, y, w, h, title):
        ax.add_patch(Rectangle((x, y), w, h, fc=PANEL, ec=LINE, lw=0.8, zorder=0))
        ax.add_patch(Rectangle((x, y + h - 5.6), w, 5.6, fc=HEAD, ec=LINE, lw=0.8, zorder=0))
        ax.text(x + w / 2, y + h - 2.9, title, ha="center", va="center", fontsize=9, fontweight="bold")

    def box(x, y, w, h, head, body, bold=True):
        ax.add_patch(Rectangle((x, y), w, h, fc="white", ec=LINE, lw=0.8, zorder=2))
        ax.text(x + 1.6, y + h - 1.4, head, va="top", fontsize=FS, fontweight="bold" if bold else "normal", zorder=3)
        for i, ln in enumerate(body.split("\n")):               # fixed line pitch
            boxed.append((ax.text(x + 1.6, y + h - 7.2 - 3.05 * i, ln, va="baseline", fontsize=FS, zorder=3), x + w, y))

    def arrow(p, q, lw=1.0, style="-|>", ls="-", conn=None):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=8, lw=lw, color=INK, ls=ls, zorder=4,
                                     shrinkA=0, shrinkB=0, connectionstyle=conn or "arc3"))

    def line(xs, ys, lw=1.0, ls="-"):
        ax.plot(xs, ys, color=INK, lw=lw, ls=ls, zorder=4, solid_capstyle="butt", solid_joinstyle="miter")

    # ------------------------------------------------------------- 1 hazards
    panel(1, 117.5, 144, 27.5, "1  Hazards for the day (Failure Mode Table)")
    box(3.0, 119.3, 68, 18.6, "Event days (11 kinds; weighted by rate in step 4)",
        "Roads only: rain; wildfire closing one road.\nGrid only: line fault, planned work, storm, PSPS.\n"
        "Both: wildfire (three roads), floods, earthquake.\nFleet only: loss of connectivity.")
    box(75.0, 119.3, 68, 18.6, "Everyday failures (every minute)",
        "Crashes and breakdowns of human-driven\nvehicles and AVs; an AV out of energy; an AV\n"
        "slowing incident clearance. Rates follow the\ntraffic and AV volume of the hour.")

    # ------------------------------------------------------------- 2 grid
    gx, gw = 1, 55
    panel(gx, 25.5, gw, 86, "2  Grid (solved first, for the whole day)")
    gb = [("Outage", "Lines, buses or the substation go out.\nEach utility (LADWP, SCE, PWP) has\n"
           "one IEEE 33-bus feeder. Every road node\nand its signals hang on one bus."),
          ("Dark buses", "Buses cut off from the substation go dark\n"
           f"at once. {C.SWITCH_MIN // 60} h after a fault, up to 2 tie\nswitches close, chosen to restore the most\ncustomers within the limits (AC power\n"
           "flow, 0.95–1.05 p.u., line ratings)."),
          ("Depot power", "Customers come first. Depot load is cut\nuntil all limits hold, so a depot gets full,\npartial or no power.")]
    hs, y, ys = [19.0, 22.0, 16.0], 104.0, []
    for (h_, b_), hh in zip(gb, hs):
        box(gx + 2, y - hh, gw - 4, hh, h_, b_)
        ys.append((y - hh, y))
        y -= hh + 8.5
    for a, b in zip(ys, ys[1:]):
        arrow((gx + gw / 2, a[0]), (gx + gw / 2, b[1]))

    # ------------------------------------------------------------- 3 roads, fleets
    rx, rw = 78, 67
    panel(rx, 25.5, rw, 86, "3  Roads, fleets and depots (each minute)")
    art, fwy = C.SIGNAL_FACTOR["art"], C.SIGNAL_FACTOR["fwy"]
    rb = [("a  Road capacity", f"Cut by closures, incidents, rain, stopped AVs\nand dark signals (×{art:g} arterial, ×{fwy:g} freeway)."),
          ("b  Remote assistance", f"Backlog grows if requests exceed the agents’\ncapacity. Wait ≥ {C.RA_LONG_STOP_MIN:g} min for {C.RA_SUSPEND_AFTER_MIN} min: service stops."),
          ("c  Move and charge", f"Fastest route; travel time $t=t_0\\,[1+{P.bpr_alpha:g}\\,(q/c)^{P.bpr_beta:g}]$.\n"
           "At a dark signal an AV may stop in its lane until\nan agent answers. AVs share their depot’s power."),
          ("d  New trips and requests", "Hourly human trips and ride requests (NHTS)."),
          ("e  Dispatch", f"Nearest idle AV of its operator with enough\nrange; none within {C.MAX_WAIT_MIN:g} min: cancelled.\nAVs with < {P.av_charge_threshold_mi:g} mi of range go to charge.")]
    hs, y, yr = [12.0, 12.0, 15.6, 8.6, 15.6], 104.2, []
    for (h_, b_), hh in zip(rb, hs):
        box(rx + 2, y - hh, rw - 6.6, hh, h_, b_)
        yr.append((y - hh, y))
        y -= hh + 3.2
    bx = rx + 2 + (rw - 6.6) / 2
    for a, b in zip(yr, yr[1:]):
        arrow((bx, a[0]), (bx, b[1]))
    mid = lambda r: (r[0] + r[1]) / 2
    xr = rx + rw - 4.6                                      # loop: next minute
    line([xr, xr + 3.6, xr + 3.6], [mid(yr[4]), mid(yr[4]), mid(yr[0])])
    arrow((xr + 3.6, mid(yr[0])), (xr, mid(yr[0])))
    ax.text(xr + 1.8, mid(yr[2]), "next minute", rotation=90, ha="center", va="center", fontsize=FS, zorder=5)

    # ------------------------------------------------------------- couplings
    arrow((gx + gw / 2, 119.3), (gx + gw / 2, 111.5))
    ax.text(gx + gw / 2 + 1.5, 114.4, "grid outages", va="center", fontsize=FS, style="italic")
    xe, xi = 82.0, 124.0                                     # event days also act on the roads and fleets directly
    line([65.0, 65.0, xe], [119.3, 114.4, 114.4])
    arrow((xe, 114.4), (xe, 111.5))
    ax.text(xe + 1.5, 114.4, "rain, closures, fleet stop", va="center", fontsize=FS, style="italic")
    arrow((xi, 119.3), (xi, 111.5))
    ax.text(xi + 1.5, 114.4, "incidents", va="center", fontsize=FS, style="italic")
    x0, x1, xm = gx + gw - 2, rx + 2, 59.5
    yd = mid(ys[1])
    lab = lambda x, y_, s: ax.text(x, y_, s, fontsize=FS, va="center", ha="left", linespacing=1.05, zorder=6,
                                   bbox=dict(fc="white", ec="none", pad=0.6))
    line([x0, xm, xm], [yd, yd, mid(yr[0])], 1.6)
    arrow((xm, mid(yr[0])), (x1, mid(yr[0])), 1.6)
    arrow((xm, yr[2][1] - 4.0), (x1, yr[2][1] - 4.0), 1.6)
    lab(60.0, mid(yr[0]) - 4.6, "A  dark signals\nslow roads")
    lab(60.0, yr[2][1] - 8.6, "B  dark signals\nstop AVs")
    yp = mid(ys[2])
    xq = 75.0
    line([x0, xq, xq], [yp, yp, yr[2][0] + 2.0], 1.6)
    arrow((xq, yr[2][0] + 2.0), (x1, yr[2][0] + 2.0), 1.6)
    lab(57.6, yp - 5.0, "C  power for\ncharging (MW)")

    # ------------------------------------------------------------- 4 outputs
    panel(1, 1, 144, 19.8, "4  Results")
    outs = [("Riders", f"% picked up within {C.MAX_WAIT_MIN:g} min;\nmean wait (capped at {C.MAX_WAIT_MIN:g})"),
            ("Traffic", "Drivers’ delay, % change\nvs ordinary weekday"),
            ("Resilience", "Service lost over 72 h;\nhours until 90% is back"),
            ("Whole year", "Ordinary + Σ w (event – ordinary)\nw = yearly rate × days / 365")]
    ws = [34.3, 31.8, 30.3, 41.9]
    x = 2.6
    for (h_, b_), w in zip(outs, ws):
        box(x, 2.6, w, 12.0, h_, b_)
        x += w + 1.0
    arrow((bx, 25.5), (bx, 20.8))
    ax.text(bx + 1.5, 23.1, "every trip and request", va="center", fontsize=FS, style="italic")
    inv = ax.transData.inverted()                          # no text may run out of its box
    for t, right, bottom in boxed:
        (x_, y_), (x2, _) = inv.transform(t.get_window_extent(fig.canvas.get_renderer()).get_points())
        assert x2 <= right - 0.4 and y_ >= bottom + 0.3, f"text leaves its box: {t.get_text()}"
    fig.savefig(path, dpi=400, facecolor="white")
    return fig


if __name__ == "__main__":
    plt.close(draw(os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures", "fig1_architecture.png")))
