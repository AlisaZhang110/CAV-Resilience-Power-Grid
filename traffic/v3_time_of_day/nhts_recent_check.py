"""
Ride-hail (taxi/limo + Uber/Lyft) weekday hourly profiles in the 2022 and 2025 NextGen NHTS public files vs 2017.

Download the CSV zips from https://nhts.ornl.gov/downloads (2017, 2022, 2025), unzip, then from the repo root:
    python traffic/v3_time_of_day/nhts_recent_check.py path/to/2017/trippub.csv path/to/2022/tripv2pub.csv path/to/2025/trippub.csv
Writes data/external/nhts_survey_comparison.csv and nhts_weekday_profiles_by_survey.csv.
Modes: 2017 TRPTRANS 17 (taxi/limo incl. Uber/Lyft); 2022 and 2025 TRPTRANS 15 (taxi/limo) + 16 (Uber/Lyft).
"""
import os
import sys
import numpy as np, pandas as pd
P17, P22, P25 = sys.argv[1:4]
EXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "data", "external")
rng = np.random.default_rng(0)


def load(path, modes):
    d = pd.read_csv(path, usecols=["HOUSEID", "STRTTIME", "TRPTRANS", "TRAVDAY", "WTTRDFIN", "CENSUS_D"])
    r = d[d.TRPTRANS.isin(modes)].copy()
    r["h"] = (pd.to_numeric(r.STRTTIME) // 100) % 24
    r["wk"] = ~r.TRAVDAY.isin([1, 7])
    return d, r


def profile(r, B=400):
    w = r[r.wk]
    sh = w.groupby("h").WTTRDFIN.sum().reindex(range(24), fill_value=0)
    share = 100 * sh / sh.sum()
    n = w.groupby("h").size().reindex(range(24), fill_value=0)
    hh = w.HOUSEID.unique(); grp = {k: v for k, v in w.groupby("HOUSEID")}
    bs = []
    for _ in range(B):
        s = pd.concat([grp[i] for i in rng.choice(hh, len(hh))])
        x = s.groupby("h").WTTRDFIN.sum().reindex(range(24), fill_value=0); bs.append(100 * x / x.sum())
    bs = np.array(bs)
    return pd.DataFrame({"hour": range(24), "share": share.values, "lo90": np.percentile(bs, 5, 0),
                         "hi90": np.percentile(bs, 95, 0), "n": n.values})


d22, r22 = load(P22, [15, 16])
d25, r25 = load(P25, [15, 16])
r22["HOUSEID"] = "22_" + r22.HOUSEID.astype(str); r25["HOUSEID"] = "25_" + r25.HOUSEID.astype(str)
both = pd.concat([r22.assign(WTTRDFIN=r22.WTTRDFIN / r22.WTTRDFIN.sum()), r25.assign(WTTRDFIN=r25.WTTRDFIN / r25.WTTRDFIN.sum())])
c = pd.read_csv(os.path.join(EXT, "chicago_tnp_2025_hourly.csv")); chi = (100 * c.weekday_trips / c.weekday_trips.sum()).values
p = pd.read_csv(os.path.join(EXT, "nhts_rideshare_profiles.csv")); us17 = p[(p.geo == "US") & (p.kind == "weekday")].sort_values("hour")
rows, profs = [], {}
for name, d, r in (("2022", d22, r22), ("2025", d25, r25), ("2022+2025", None, both)):
    pr = profile(r); profs[name] = pr
    rows.append(dict(survey=name, all_trips=len(d) if d is not None else len(d22) + len(d25),
                     households=d.HOUSEID.nunique() if d is not None else d22.HOUSEID.nunique() + d25.HOUSEID.nunique(),
                     ridehail_trips=len(r), ridehail_households=r.HOUSEID.nunique(), weekday_trips=int(r.wk.sum()),
                     pacific_trips=int((r.CENSUS_D == 9).sum()), empty_weekday_hours=int((pr.n == 0).sum()),
                     band_width_pts=round((pr.hi90 - pr.lo90).mean(), 2),
                     corr_chicago=round(np.corrcoef(pr.share, chi)[0, 1], 3),
                     pct_trips_other_hour_vs_chicago=round(0.5 * np.abs(pr.share.values - chi).sum(), 1)))
# 2017 national with bootstrap too
t17 = pd.read_csv(P17, usecols=["HOUSEID", "STRTTIME", "TRPTRANS", "TRAVDAY", "WTTRDFIN"])
r17 = t17[t17.TRPTRANS == 17].copy(); r17["h"] = (r17.STRTTIME // 100) % 24; r17["wk"] = ~r17.TRAVDAY.isin([1, 7])
pr17 = profile(r17, B=200); profs["2017"] = pr17
rows.insert(0, dict(survey="2017", all_trips=len(t17), households=t17.HOUSEID.nunique(), ridehail_trips=len(r17),
                    ridehail_households=r17.HOUSEID.nunique(), weekday_trips=int(r17.wk.sum()), pacific_trips=None,
                    empty_weekday_hours=int((pr17.n == 0).sum()), band_width_pts=round((pr17.hi90 - pr17.lo90).mean(), 2),
                    corr_chicago=round(np.corrcoef(pr17.share, chi)[0, 1], 3),
                    pct_trips_other_hour_vs_chicago=round(0.5 * np.abs(pr17.share.values - chi).sum(), 1)))
s = pd.DataFrame(rows); s.to_csv(os.path.join(EXT, "nhts_survey_comparison.csv"), index=False)
pd.concat([v.assign(survey=k) for k, v in profs.items()]).to_csv(os.path.join(EXT, "nhts_weekday_profiles_by_survey.csv"), index=False)
print(s.to_string(index=False))

# human-driver weekday profile, post-COVID check: 2025 NHTS Pacific division (no state code in the public file)
# driver car / van / SUV / pickup trips vs the 2017 LA-metro profile the model uses (demand_profiles.csv)
t = pd.read_csv(P25, usecols=["STRTTIME", "TRPTRANS", "TRAVDAY", "WTTRDFIN", "CENSUS_D", "DRVR_FLG", "VMT_MILE"])
x = t[(t.CENSUS_D == 9) & t.TRPTRANS.isin([1, 2, 3, 4]) & (t.DRVR_FLG == 1) & ~t.TRAVDAY.isin([1, 7])].copy()
x["h"] = (pd.to_numeric(x.STRTTIME) // 100) % 24
x["v"] = x.WTTRDFIN * x.VMT_MILE.clip(lower=0)
tr = x.groupby("h").WTTRDFIN.sum().reindex(range(24), fill_value=0)
vm = x.groupby("h").v.sum().reindex(range(24), fill_value=0)
old = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "demand_profiles.csv"))
pd.DataFrame({"hour": range(24), "la2017": (100 * old.human_trips_weekday / old.human_trips_weekday.sum()).round(2),
              "pacific2025": (100 * tr / tr.sum()).round(2).values,
              "pacific2025_vmt": (100 * vm / vm.sum()).round(2).values}) \
    .to_csv(os.path.join(EXT, "human_profile_2017_vs_2025.csv"), index=False)
print("2025 Pacific weekday driver trips:", len(x))
