# CAV Charging-Depot Resilience: Coupled Power–Transportation Simulation

GIRS Project #4. A 10-node prototype of LA's Westside–Downtown–Pasadena corridor. Autonomous ride-hail vehicles (AVs)
share the roads with human drivers and charge at depots fed by a distribution feeder. Hazards from the Failure Mode
Table close roads, cut road capacity, black out depots and turn off traffic signals. The simulation compares depot
locations and depot-sharing strategies by how well the fleet keeps serving trips through those hazards.

## Main parts

| Part | Where | What it does |
|---|---|---|
| Hazard layer | `data/Failure_Mode_Table.xlsx` | Rates, durations and footprints for every hazard row (traffic, AV, weather, grid, wildfire, flood, earthquake) |
| Traffic layer | `traffic/v3_time_of_day/` | 10-node road graph, hourly human and AV demand, BPR congestion, AV dispatch and charging |
| Grid layer | `grid/grid_layer/` | IEEE 33-bus feeder, line outages, restoration switching, power flow, depot curtailment |
| Coupled model | `coupled/` | Links the layers every minute: one feeder per utility, power at each depot, dark traffic signals, remote-assistance queue; one or more fleets with shared or exclusive depots |
| Experiments | `coupled/experiments.py` | 5th-depot placement, second fleet (shared vs exclusive depots), dark-signal range, remote-assistance sensitivity, coupling ablation, bus-mapping test |
| Resilience | `coupled/resilience.py` | Service lost in the 72 h after an event, time to recover |
| Paper figure and table | `coupled/model_diagram.py`, `coupled/parameter_table.py` | Model diagram and table of every parameter, read from the code |
| Earlier studies (model before Dec 26, 2026) | `coupled/feeder_sensitivity.py`, `grid_coupling_studies.py`, `hazard_contributions.py` | N-1 depot outages with two-way grid load, per-hazard contributions, post-COVID demand rerun |
| Traffic metric, vehicle counts | `coupled/traffic_metric.py`, `fleet_scale.py` | % change in delay from baseline traffic; 100-10,000 vehicles with 2-10% AVs |
| Data checks (Dec 2026) | `coupled/empty_miles_check.py`, `coupled/data_checks.py`, `traffic/v3_time_of_day/nhts_*.py` | Demand-profile and empty-mile checks against outside data |
| Presentations | `docs/presentations/` | Advisor update decks |
| Earlier versions | `traffic/v2_failure_mode_2/`, `grid/legacy/` | Superseded, kept for comparison |

Most folders have their own README with the details.

## Data

| Data | Used for | Source | In this repo |
|---|---|---|---|
| Failure Mode Table | Hazard rates, durations, footprints | Compiled for this project; sources on its *Sources* sheet | `data/Failure_Mode_Table.xlsx` |
| 2017 National Household Travel Survey (NHTS) | Hourly shape of human driving (LA metro) and of AV ride-hail requests (national, mode 17 taxi / Uber / Lyft) | FHWA, https://nhts.ornl.gov/downloads | Profiles only: `traffic/v3_time_of_day/demand_profiles.csv`. Raw files are not committed; download the 2017 CSV zip and run `build_profiles.py` |
| 2022 and 2025 NHTS | Checked as replacements; too few ride-hail trips (93 / 252 weekday) and no state code | FHWA, https://nhts.ornl.gov/downloads | Summaries: `data/external/nhts_*.csv` (script: `traffic/v3_time_of_day/nhts_recent_check.py`) |
| Chicago ride-hail trips, 2025 | Post-COVID hourly shape of ride-hail demand (test of the NHTS profile) | City of Chicago, Transportation Network Providers – Trips (2025-), dataset `6dvr-xwnh` | `data/external/chicago_tnp_2025_hourly.csv`, queries in `chicago_queries.txt` |
| IEEE 33-bus test feeder | Distribution grid | Baran & Wu (1989), via pandapower | Built in code |
| Utility reliability reports | Outage rates and lengths of SCE, LADWP and PWP | SCE (2025 report), LADWP (2025-26 plan), EIA Form 861 | Failure Mode Table; `coupled/config.py` |
| LA congestion delay, 2024 | Size and hourly shape of baseline traffic | TTI, *2025 Urban Mobility Report* | Typed into `coupled/config.py` |
| Published benchmarks | LA ride-hail timing (Brown 2018, UCLA), Waymo empty miles (Abdelhalim 2026, CPUC filings), dark-signal capacity, Dec 2025 SF outage | Listed in `coupled/README.md` and the presentation source slides | Typed into code with a citation comment |

Placeholders (not data): the node-to-feeder-bus mapping, wildfire / floodplain tags, PSPS probability, dark-signal
capacity factors. The remote-assistance queue is calibrated to one event (San Francisco, Dec 2025). They are marked `[ASSUMPTION]` in `coupled/config.py`.

## Running

```bash
pip install -r requirements.txt
PYTHONPATH=. python -m coupled.experiments all            # placement, fleets, sensitivity, ablation, mapping
PYTHONPATH=. python -m coupled.resilience                 # four-day runs
PYTHONPATH=. python -m coupled.report                     # tables and figures
```

Results go to `coupled/results/` and figures to `coupled/figures/`.
