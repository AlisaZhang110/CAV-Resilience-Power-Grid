"""
data_checks.py -- figures for the Dec 2026 demand and empty-mile checks.

Inputs (data/external/):
  nhts_rideshare_profiles.csv / _summary.csv  from traffic/v3_time_of_day/nhts_rideshare_profiles.py (2017 NHTS trippub.csv)
  chicago_tnp_2025_hourly.csv                City of Chicago TNP trips (2025-), 20 weekdays + 8 weekend days (chicago_queries.txt)
  results/empty_miles_summary.csv            from coupled/empty_miles_check.py
Published benchmarks typed in below, with page / source:
  Brown (2018) dissertation, UCLA: Lyft trips in LA County, Sep-Nov 2016 (6.34 M trips).
    weekend 32% (p. 49); weekday 6:00-8:59 = 10% of all trips, 16:00-18:59 = 13% (p. 50)
  Abdelhalim (2026), Findings, doi 10.32866/001c.161870: Waymo CPUC filings Aug 2023 - Dec 2025.
    passenger-on-board share of miles 53.6% overall, 55-57% since mid-2025; deadhead 5.1 -> 2.8 mi per trip;
    13,790,147 trips, 86,269,177 VMT (-> 3.35 passenger miles per trip, derived)

    python -m coupled.data_checks
"""
import os
import numpy as np
import pandas as pd
from .report import plt, _vgrid, _hgrid, _note, BLUE, ORANGE, AQUA, INK, INK2, MUTED, GRID

HERE = os.path.dirname(os.path.abspath(__file__))
EXT = os.path.join(HERE, "..", "data", "external")
FIG = os.path.join(HERE, "figures")
RES = os.path.join(HERE, "results")


def fig_demand():
    p = pd.read_csv(os.path.join(EXT, "nhts_rideshare_profiles.csv"))
    s = pd.read_csv(os.path.join(EXT, "nhts_rideshare_summary.csv")).set_index("geo")
    c = pd.read_csv(os.path.join(EXT, "chicago_tnp_2025_hourly.csv"))
    h = np.arange(24)
    us = p[(p.geo == "US") & (p.kind == "weekday")].sort_values("hour")
    ca = p[(p.geo == "CA") & (p.kind == "weekday")].sort_values("hour")
    chi = 100 * c.weekday_trips / c.weekday_trips.sum()
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(wspace=0.3, width_ratios=[1.35, 1]))
    ax = axes[0]
    ax.fill_between(h, ca.lo90, ca.hi90, color=ORANGE, alpha=0.15, lw=0, label="California, 90% band (household bootstrap)")
    ax.plot(h, ca.share, color=ORANGE, lw=1.6, marker="o", ms=3,
            label=f"NHTS 2017, California households (n = {int(s.loc['CA', 'weekday_n'])} trips)")
    ax.plot(h, us.share, color=BLUE, lw=2.2, label=f"NHTS 2017, all US = model now (n = {int(s.loc['US', 'weekday_n'])})")
    ax.plot(h, chi, color=INK, lw=1.6, ls="--", label="Chicago 2025, all ride-hail trips (~5 M)")
    ax.set_xticks(range(0, 24, 3), [f"{x:02d}:00" for x in range(0, 24, 3)])
    ax.set_xlabel("hour the trip starts (weekdays)")
    ax.set_ylabel("% of the day's ride-hail trips")
    _hgrid(ax)
    ax.set_title("Hourly shape of weekday ride-hail demand", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    ax = axes[1]
    wd, we = c.weekday_trips.sum() / 20, c.weekend_trips.sum() / 8
    tot = 5 * wd + 2 * we
    chi_b = [100 * 2 * we / tot, 100 * c.weekday_trips[6:9].sum() / 4 / tot, 100 * c.weekday_trips[16:19].sum() / 4 / tot]
    metr = ["Weekend share\nof all trips", "Weekday 6-9 am\nshare of all trips", "Weekday 4-7 pm\nshare of all trips"]
    rows = [("LA Lyft 2016, 6.3 M trips (Brown 2018)", [32, 10, 13], GRID),
            ("NHTS 2017, all US (model)", list(s.loc["US", ["weekend_share", "wkday_am_6_9_of_all", "wkday_pm_16_19_of_all"]]), BLUE),
            ("NHTS 2017, California", list(s.loc["CA", ["weekend_share", "wkday_am_6_9_of_all", "wkday_pm_16_19_of_all"]]), ORANGE),
            ("NHTS 2017, LA metro (193 trips)", list(s.loc["LA", ["weekend_share", "wkday_am_6_9_of_all", "wkday_pm_16_19_of_all"]]), "#f3b98f"),
            ("Chicago 2025, all ride-hail", chi_b, INK)]
    x = np.arange(len(metr))
    wbar = 0.16
    for i, (lab, vals, col) in enumerate(rows):
        b = ax.bar(x + (i - 2) * wbar, vals, width=wbar, color=col, label=lab, edgecolor="white", lw=0.5)
        for xi, v in zip(x + (i - 2) * wbar, vals):
            ax.text(xi, v + 0.6, f"{v:.0f}", ha="center", fontsize=7, color=INK2)
    ax.set_xticks(x, metr, fontsize=8.5)
    ax.set_ylabel("% of the week's ride-hail trips")
    _hgrid(ax)
    ax.set_title("Checks against the one large LA dataset", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper right")
    ax.set_ylim(0, 50)
    fig.suptitle("Is the national 2017 NHTS profile still a good stand-in for LA ride-hail?", x=0.01, ha="left",
                 fontsize=13, fontweight="bold", y=1.03)
    _note(fig, "NHTS: travel mode 17 (taxi / limo incl. Uber / Lyft), trip weights. Chicago: city TNP data, 4 sample weeks "
          "of 2025, start times rounded to 15 min by the city. Brown (2018) pp. 49-50.", y=-0.08)
    fig.savefig(os.path.join(FIG, "fig15_demand_profiles.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)


def fig_empty():
    m = pd.read_csv(os.path.join(RES, "empty_miles_summary.csv")).set_index("layout")
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw=dict(wspace=0.35))
    ax = axes[0]
    rows = [("Model: existing 4 depots", m.loc["base", "share_with_rider_pct"], m.loc["base", "share_to_pickup_pct"],
             m.loc["base", "share_to_charger_pct"], None),
            ("Model: + Downtown depot", m.loc["+6", "share_with_rider_pct"], m.loc["+6", "share_to_pickup_pct"],
             m.loc["+6", "share_to_charger_pct"], None),
            ("Waymo CA, Aug 2023-Dec 2025", 53.6, None, None, 100 - 53.6),
            ("Waymo CA, since mid-2025", 56.0, None, None, 44.0)]
    for i, (lab, pax, pick, chg, emp) in enumerate(rows):
        ax.barh(i, pax, color=BLUE, height=0.55, label="rider on board" if i == 0 else None)
        if emp is None:
            ax.barh(i, pick, left=pax, color=ORANGE, height=0.55, label="driving to a pickup" if i == 0 else None)
            ax.barh(i, chg, left=pax + pick, color=AQUA, height=0.55, label="driving to a charger" if i == 0 else None)
        else:
            ax.barh(i, emp, left=pax, color=MUTED, height=0.55,
                    label="no rider: to pickup + repositioning + other (not split)" if i == 2 else None)
        ax.text(pax / 2, i, f"{pax:.0f}%" + (" (55-57%)" if "since" in lab else ""), ha="center", va="center",
                color="white", fontsize=8.5, fontweight="bold")
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    _vgrid(ax)
    ax.set_xlabel("% of AV miles")
    ax.set_title("Share of miles with a rider on board", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.17), ncol=2)
    ax = axes[1]
    labs = ["rider miles\nper trip", "empty miles\nper trip"]
    vals = [("Model, existing 4", [m.loc["base", "rider_mi_per_trip"], m.loc["base", "empty_mi_per_trip"]], BLUE),
            ("Model, + Downtown", [m.loc["+6", "rider_mi_per_trip"], m.loc["+6", "empty_mi_per_trip"]], "#a9c8ee"),
            ("Waymo CA (end 2025 for empty)", [86269177 * 0.536 / 13790147, 2.8], INK)]
    x = np.arange(2)
    for i, (lab, v, col) in enumerate(vals):
        ax.bar(x + (i - 1) * 0.26, v, width=0.26, color=col, label=lab)
        for xi, vv in zip(x + (i - 1) * 0.26, v):
            ax.text(xi, vv + 0.2, f"{vv:.1f}", ha="center", fontsize=8, color=INK2)
    ax.set_xticks(x, labs)
    ax.set_ylabel("miles")
    _hgrid(ax)
    ax.set_title("Why: model trips are ~4x longer", fontsize=11)
    ax.legend(fontsize=7.5, frameon=False, loc="upper right")
    fig.suptitle("Empty miles: model vs Waymo's California filings", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", y=1.03)
    _note(fig, "Model: 30 ordinary weekdays per layout, 2.0 mi/kWh; the model has no cruising or rebalancing. Waymo: "
          "Abdelhalim (2026), Findings, from CPUC quarterly data,\nstatewide (LA not "
          "separated); 3.35 rider mi/trip derived from 86.3 M miles x 53.6% / 13.8 M trips.", y=-0.2)
    fig.savefig(os.path.join(FIG, "fig16_empty_miles.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)




def fig_sources():
    """fig17: why the 2017 NHTS: ride-hail sample per public source, and the 2017 vs 2025 vs Chicago shapes."""
    s = pd.read_csv(os.path.join(EXT, "nhts_survey_comparison.csv")).set_index("survey")
    pr = pd.read_csv(os.path.join(EXT, "nhts_weekday_profiles_by_survey.csv"))
    c = pd.read_csv(os.path.join(EXT, "chicago_tnp_2025_hourly.csv"))
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(wspace=0.45, width_ratios=[0.9, 1.3]))
    ax = axes[0]
    bars = [("NHTS 2017", s.loc["2017", "weekday_trips"], BLUE), ("NHTS 2022", s.loc["2022", "weekday_trips"], ORANGE),
            ("NHTS 2025", s.loc["2025", "weekday_trips"], ORANGE), ("NHTS 2017,\nCalifornia only", 482, "#f3b98f")]
    y = np.arange(len(bars))
    for i, (lab, v, col) in enumerate(bars):
        ax.barh(i, v, color=col, height=0.55)
        ax.text(v + 30, i, f"{int(v):,}", va="center", fontsize=9, color=INK2)
    ax.set_yticks(y, [b[0] for b in bars])
    ax.invert_yaxis()
    _vgrid(ax)
    ax.set_xlim(0, 2500)
    ax.set_xlabel("weekday ride-hail + taxi trips in the public file")
    ax.set_title("Sample size per public survey", fontsize=11)
    ax = axes[1]
    h = np.arange(24)
    p25 = pr[pr.survey == "2025"].sort_values("hour")
    p17 = pr[pr.survey == "2017"].sort_values("hour")
    ax.fill_between(h, p25.lo90, p25.hi90, color=ORANGE, alpha=0.15, lw=0, label="NHTS 2025, 90% band")
    ax.plot(h, p25.share, color=ORANGE, lw=1.6, marker="o", ms=3, label="NHTS 2025 (252 trips)")
    ax.plot(h, p17.share, color=BLUE, lw=2.2, label="NHTS 2017 (2,092 trips) = model")
    ax.plot(h, 100 * c.weekday_trips / c.weekday_trips.sum(), color=INK, lw=1.6, ls="--",
            label="Chicago 2025 city data (~5 M trips)")
    ax.set_xticks(range(0, 24, 3), [f"{x:02d}:00" for x in range(0, 24, 3)])
    ax.set_xlabel("hour the trip starts (weekdays)")
    ax.set_ylabel("% of the day's trips")
    _hgrid(ax)
    ax.legend(fontsize=7.5, frameon=False, loc="upper left")
    ax.set_title("Weekday hourly shape", fontsize=11)
    fig.suptitle("Newer NHTS years are too small for an hourly ride-hail profile", x=0.01, ha="left", fontsize=13,
                 fontweight="bold", y=1.03)
    _note(fig, "NHTS modes: 2017 code 17 (taxi / limo incl. Uber / Lyft); 2022 and 2025 codes 15 + 16 (taxi / limo, "
          "Uber / Lyft). 2022 and 2025 public files have no state or metro code. Bands: household bootstrap.", y=-0.08)
    fig.savefig(os.path.join(FIG, "fig17_data_sources.png"), dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_demand()
    fig_empty()
    fig_sources()
