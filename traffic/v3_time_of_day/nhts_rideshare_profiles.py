"""
California and LA ride-hail (TRPTRANS 17) hourly profiles from the 2017 NHTS trip file, vs national.

    python traffic/v3_time_of_day/nhts_rideshare_profiles.py path/to/2017/trippub.csv
Writes data/external/nhts_rideshare_profiles.csv and nhts_rideshare_summary.csv (90% bands: household bootstrap).
"""
import os
import sys
import numpy as np
import pandas as pd

path = sys.argv[1]
cols = ["HOUSEID", "STRTTIME", "TRPTRANS", "TRAVDAY", "HHSTATE", "HH_CBSA", "WTTRDFIN", "TRPMILES"]
d = pd.read_csv(path, usecols=cols, dtype={"HH_CBSA": str, "HHSTATE": str})
d = d[d.TRPTRANS == 17].copy()
d["h"] = (d.STRTTIME // 100) % 24
d["kind"] = np.where(d.TRAVDAY.isin([1, 7]), "weekend", "weekday")
geo = {"US": d, "CA": d[d.HHSTATE == "CA"], "LA": d[d.HH_CBSA == "31080"]}

rows, summ = [], []
rng = np.random.default_rng(0)
for g, x in geo.items():
    for k in ("weekday", "weekend"):
        y = x[x.kind == k]
        w = y.groupby("h").WTTRDFIN.sum().reindex(range(24), fill_value=0)
        n = y.groupby("h").size().reindex(range(24), fill_value=0)
        share = 100 * w / w.sum()
        # household bootstrap, 90% band on hourly share
        hh = y.HOUSEID.unique()
        boots = []
        if g != "US":
            grp = {h_: v for h_, v in y.groupby("HOUSEID")}
            for _ in range(400):
                s = pd.concat([grp[i] for i in rng.choice(hh, len(hh))])
                ww = s.groupby("h").WTTRDFIN.sum().reindex(range(24), fill_value=0)
                boots.append(100 * ww / ww.sum())
            b = np.array(boots)
            lo, hi = np.percentile(b, 5, axis=0), np.percentile(b, 95, axis=0)
        else:
            lo = hi = np.full(24, np.nan)
        for h in range(24):
            rows.append(dict(geo=g, kind=k, hour=h, share=share[h], lo90=lo[h], hi90=hi[h], n=int(n[h])))
    wd, we = x[x.kind == "weekday"], x[x.kind == "weekend"]
    W = x.WTTRDFIN.sum()
    # Brown (2018) style benchmarks, as share of ALL trips (weekday + weekend)
    am = wd[wd.h.between(6, 8)].WTTRDFIN.sum() / W
    pm = wd[wd.h.between(16, 18)].WTTRDFIN.sum() / W
    night = we[we.h.between(1, 3)].WTTRDFIN.sum() / we.WTTRDFIN.sum()
    late = wd[wd.h.isin([22, 23, 0, 1])].WTTRDFIN.sum() / wd.WTTRDFIN.sum()
    summ.append(dict(geo=g, trips_n=len(x), households_n=x.HOUSEID.nunique(), weekday_n=len(wd), weekend_n=len(we),
                     weekend_share=100 * we.WTTRDFIN.sum() / W, wkday_am_6_9_of_all=100 * am,
                     wkday_pm_16_19_of_all=100 * pm, weekend_1_4am_of_weekend=100 * night,
                     weekday_22_02_of_weekday=100 * late,
                     weekday_peak_hour=int(wd.groupby("h").WTTRDFIN.sum().idxmax())))
EXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "external")
pd.DataFrame(rows).to_csv(os.path.join(EXT, "nhts_rideshare_profiles.csv"), index=False)
s = pd.DataFrame(summ)
s.to_csv(os.path.join(EXT, "nhts_rideshare_summary.csv"), index=False)
print(s.round(1).to_string(index=False))
