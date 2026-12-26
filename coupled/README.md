# Coupled grid + traffic + fleet simulation: where should the 5th depot go?

GIRS Project #4. This folder couples the grid layer (`../grid`) and the traffic layer (`../traffic/v3_time_of_day`),
adds the remaining Failure Mode Table rows, and runs two experiments:

1. **Placement.** Waymo already has depots at **Santa Monica (1), Sawtelle (2), LAX (4), Culver City (5)**.
   Which of the other six nodes is the best place for one more depot?
2. **Second fleet.** Tesla adds its own fleet (1/3, 2/3 or 1x Waymo's size). Should the depots be **universal**
   (every company charges anywhere) or **exclusive** (Tesla gets its own new depot, Waymo keeps its four)?
   Where should the new depot go in each case?

Tags follow the rest of the repo: **[DOC]** Failure Mode Table / notes · **[DATA]** computed from a public
dataset · **[SRC]** an outside source listed under *Sources* · **[USER]** task spec · **[ASSUMPTION]** · **GAP**.
Every number in the code carries one of these in `config.py` or `scenarios.py`.

**Settings changed on Dec 26, 2026** to those of the Dec 18 deck; every result below was rerun or checked at them:
2.0 mi/kWh (was 3.5), 35-min sessions in depot choice (was 20), Hollywood outside the PSPS zone (feeder bus 28, was 29)
but dark on 3-road wildfire days, and the dark-signal stall at exactly 50% (averaged over with / without, not drawn).

![Coupling](figures/fig1_architecture.png)

---

## Quick start

```bash
pip install -r ../requirements.txt
cd ..                                            # repo root
export PYTHONPATH=.
python -m coupled.check_av_demand                # is AV demand a scaled-down ride-hail stream?
python -m coupled.calibrate_row8                 # row 8 probability (already set in config.py)
python -m coupled.experiments all                # 5,351 simulated days, ~70 min on 2 cores
python -m coupled.traffic_metric run             # % change from baseline traffic, ~30 min on 2 cores
python -m coupled.fleet_scale run               # vehicle-count runs, ~14 min on 2 cores; then: report
python -m coupled.report                         # tables -> results/, figures -> figures/
```

| File | What it is |
|---|---|
| `config.py` | Every assumption: depots, node <-> bus table, hazard zones, dark-signal factors, new failure-mode parameters, fleets |
| `scenarios.py` | Hazard layer: Failure Mode Table rows -> the events of one simulated day, with annual rates |
| `sim.py` | `CoupledSim`: traffic v3 + grid layer + several fleets + the new failure modes |
| `experiments.py` | Placement, multi-fleet and showcase runs (common random numbers, 2 worker processes) |
| `report.py` | Annual weighting, paired differences, figures, `results/summary.md` |
| `traffic_metric.py` | Traffic metric: % change in congestion delay from baseline traffic (section 4), its runs, tables and fig 19 |
| `signal_sensitivity.py` | Dark-signal delay for other arterial capacity factors (section 5.2) |
| `fleet_scale.py` | 100 to 10,000 vehicles with 2-10% AVs (section 5.5), fig 20 |
| `check_av_demand.py`, `calibrate_row8.py` | The AV demand check and the row-8 calibration |
| `results/` | One row per simulated day (`*_runs.csv`) and the summaries |
| `figures/` | Everything below, at 180 dpi for slides |

---

## 1. How the layers are coupled

### Depot <-> bus table

Every road node gets a feeder bus. The bus powers that node's depot (if built) **and** its traffic signals.
The IEEE 33-bus feeder has no geography, so the mapping is an **[ASSUMPTION]** chosen to put each node on the
placeholder hazard zone that matches its real exposure:

| Node | Bus | Feeder position | Hazard zone |
|---|---|---|---|
| 1 Santa Monica (existing) | 21 | upper lateral, strong | WUI / PSPS (SCE; Palisades edge) |
| 2 Sawtelle (existing) | 3 | trunk | — |
| 3 West Hollywood | 7 | main feeder, mid | — |
| 4 LAX (existing) | 26 | lower lateral | — |
| 5 Culver City (existing) | 22 | lateral 2 | 500-yr floodplain (Ballona Creek) |
| 6 Downtown LA | 2 | trunk, next to the substation | — |
| 7 Playa del Rey | 23 | lateral 2 | 100-yr floodplain (Ballona wetlands) |
| 8 Mid-City | 10 | main feeder, weak | — |
| 9 Hollywood | 28 | lower lateral, just upstream of the WUI zone | dark on 3-road wildfire days only (LADWP) |
| 10 Pasadena | 32 | end of lower lateral, weakest | WUI / PSPS (PWP; San Gabriel foothills) |

A PSPS darkens 2 nodes, Santa Monica and Pasadena; row 12 defines it as >= 3. Hollywood is served by LADWP, which runs no
proactive PSPS, but LADWP did cut power in the January 2025 fire areas, so Hollywood goes dark on 3-road wildfire days.

![Network](figures/fig2_network.png)

### Grid -> depots: partial capacity

Every simulated minute the grid layer takes the active outages, runs topology -> tie switching -> AC power flow ->
curtailment, and returns each built depot's **deliverable MW** (each depot asks for its rated
2 ports x 108 kW = 0.216 MW [DOC: 1.8 kWh/min]).

- **0 MW**: the depot is dark. Charging sessions stop, queued AVs leave, AVs route to another depot.
- **Between 0 and rated**: partial capacity. The available power is split among the AVs plugged in, so each
  session runs slower (`depot_rate()` in `sim.py`). Depot choice accounts for this: an AV picks the depot with the
  lowest drive time + expected queue + extra charging time.
- This is **one-way** coupling (the grid sets each depot's available capacity at rated demand). Two-way coupling
  (fleet demand changing the feeder's voltage) only matters when several depots on one weak feeder draw at once;
  it is the next step if depots get larger (see the N-1 study, fig 10).

### Grid -> traffic: dark signals become congestion automatically

When a node's bus is dark **after switching**, its traffic signals are dark. A dark signal is legally an all-way
stop [SRC: Toronto, ODOT and Jefferson County guidance]. Every edge touching that node gets a capacity factor:

| Edge class | Factor | Basis |
|---|---|---|
| Arterial | x 0.40 | Signalized lane ~1,900 veh/h of green x g/C 0.45 ~ 850 veh/h/lane [SRC: HCM via NCHRP]; an all-way stop moves 400-1,400 veh/h for the **whole intersection** [SRC: Al-Kaisy & Doruk 2023]. For two 2-lane arterials that is ~0.2-0.3; 0.40 allows for officers and turn bays [ASSUMPTION within the range] |
| Freeway | x 0.85 | Mainline is unaffected; the model's freeway edges include surface access (v3 README) [ASSUMPTION] |
| Battery backup | first 6 h: half the loss | About half of Austin's signals have batteries lasting up to 6 h [SRC: Austin Monitor 2023]. No LA figure found (GAP) |

The factor multiplies the edge's BPR capacity, so the extra delay comes out of the existing congestion model with
no separate rule. Switching it off (`signals=False`) gives the uncoupled comparison in fig 5.

### Grid -> fleet: row 7 triggered by dark signals

In the 20 Dec 2025 San Francisco outage, Waymo's vehicles stopped at dark intersections and Waymo suspended service
until the next afternoon [SRC: AP, Wards Auto; DOC row 7]. Here, when **>= 3 of the 10 nodes** have dark signals,
each company stalls with probability 0.5 [ASSUMPTION: one documented event]. A stall: ~3% of moving AVs need a 1-2 h
manual retrieval and block a lane; the rest stop 2-10 min; dispatch is suspended for 6-20 h [DOC]. Waymo announced
a fleet update in January 2026 for region-wide outages [SRC: Wards Auto], so every result is also reported with
this trigger switched off.

---

## 2. Failure modes: how each one is implemented

Function names below are methods of `CoupledSim` (`sim.py`) unless marked `v3` (inherited unchanged from
`traffic/v3_time_of_day/av_traffic_sim_tod.py`), `scenarios.py`, or `grid_layer`.

### 2.0 The loop

One simulated day is `CoupledSim(...).run()`, which calls `step()` 1,440 times (one per minute). Each minute:

1. Roll the flow window: each road direction's entry log keeps only the last 60 minutes.
2. `update_hazards()`: grid state first, then v3's hazard rows (`super().update_hazards()`, which also expires old
   events), then rows 3 / 6.
3. Move vehicles: `advance()` for cars on a road, `take_next_edge()` for cars that had no route, `step_charging()`,
   and `send_to_charger()` for idle AVs below 50 mi.
4. New human trips and AV requests for this minute.
5. `dispatch()` matches pending requests to idle AVs.

`routes()` (v3) recomputes the fastest path between every pair of nodes once per minute from current congested
times, skipping closed roads. Vehicles re-plan at every node, so rerouting around any hazard is automatic.

### 2.1 How a hazard acts on the network

| Effect | Stored in | Consequence |
|---|---|---|
| Road closed (both directions) | `self.blocked[edge] = (end, row)` via `_block()` (v3) | `cap_factor()` = 0; `routes()` drops the road; cars already on it stop (`advance()` counts `stuck_min`) |
| Capacity cut (one direction) | `self.cap_events[(u, v)]` = list of `(end, factor, row)` | multiplies into `cap_factor()` |
| Depot dark | `self.dark[node]` via `_dark()` (v3) | sessions stop, queue cleared, depot skipped |
| Depot partial | `self.depot_mw[node]` | slower charging (2.3) |
| Dark signals | `self.sig_dark[node] = minute it went dark` | extra factor in `cap_factor()` (2.4) |

`cap_factor(u, v)` = 0 if closed; otherwise the **product** of all active cuts on that road direction, x 0.92 on a
rain day, x the dark-signal factor. Independent cuts compound: an incident (x0.5) during earthquake inspections (x0.7)
leaves 0.35 of capacity.

**Cars already on a road when its capacity changes.** A car's time on a road is set when it enters, from BPR at the
flow it entered with. If the road's capacity factor changes while the car is on it (incident, dark signals, cut
lifted), `_rescale_for_capacity()` multiplies its remaining time by TTI(new factor) / TTI(old factor) at that entry
flow (`_tti()`); `take_next_edge()` stores the entry flow and factor. Flow changes alone do not touch cars already on
the road (as in v3). A closure still stops the car outright.

### 2.2 Rows sampled inside every simulated day

All use the same rate conversion: lambda per hour = column H [DOC] x 24 x (that hour's share of the day's human VMT for
human-caused rows, or of AV trips for AV-caused rows) x 2.33 on a rain day; probability in a minute =
1 - exp(-lambda / 60). The x24 weighting keeps the daily total equal to the table's rate while putting events where the
traffic is.

| Row | Functions | Rule | Reasoning |
|---|---|---|---|
| 1, 4 Incident, capacity cut (human / AV) | `Sim.update_hazards()` (v3), `sample_reduce_event()` | Rate H split over all 17 roads; one direction (50/50); 15-24 min; 10.3% in a travel lane keep 0.35-0.78 of capacity, the rest keep 0.81-0.99 | Duration from LA FSP on-scene time [DOC]; lane share [DOC Assumptions!C32]; factors [DOC Lindley]. Uniform shapes [ASSUMPTION] |
| 2, 5 Incident, road closed (human / AV) | `Sim.update_hazards()`, `sample_block_duration()`, `_block()` | Freeway roads only, both directions, N(60, 20) min clipped to 30-120 | Table applies these rows to freeways [DOC]; duration from v2 |
| 3, 6 Major incident, >= 3 roads | `update_hazards()` (own stream `r3`) | Rate H region-wide (row 3 timed by human VMT, row 6 by AV trips). One random road closed for N(3.3 h, 0.8) clipped to 2-5.6 h; two roads sharing a node with it cut to 0.35-0.78, both directions, for the same time | Table's definition ">= 3 roads, closure / diversion"; 3.3 h Caltrans mean [DOC]; spread and diversion factor [ASSUMPTION]. The table calls this rate an upper bound (~1 event per 5 days) |
| 1b Rain day | `Params.rain_day`, `cap_factor()` | Scenario: every road x0.92; rows 1-6 x2.33 | x2.33 from I-880 accident data [DOC]; x0.92 [ASSUMPTION; table GAP] |
| 1c Recurring congestion | `travel_time()` (v3) | Not an event: BPR + hourly demand | — |
| 7b Battery depletion | `advance()`, `_strand_on_edge()` (stream `r_7b`) | Each minute, an AV's energy used so far on the road = miles x share of the traversal done. If that reaches its remaining range, it stops **on that road**, any rider is logged unserved, and the road direction is cut to 0.35-0.78 for 30-60 min | Table: stuck in lane until towed; AAA 30-60 min [DOC]. Rare, because dispatch refuses trips the AV can't finish with a 10-mi reserve |
| 8 AV obstructs clearance | `_log_event()` (stream `r_amp`) | When a row 1, 2 or 3 incident starts on a road with an AV driving on it: with p = 0.000184, +5 / +15 / +30 min. A row-3 extension also extends its two diversion roads | Table: multiplier on clearance when an AV is present [DOC]. `calibrate_row8.py`: 37.9 incidents/day start with an AV present, so p = 0.17 x 15 / (365 x 37.9) gives 0.17 obstructions per AV-year [DOC SFFD] |
| 7 Fleet-wide stall | `start_stall()` (stream `r_stall`); trigger in `update_hazards()` (stream `r_cond`); scenario `s_stall()` | Company dispatch paused 6-20 h (`self.paused`); ~3% of its moving AVs stall 60-120 min, cut their lane to 0.35-0.78, then leave service (rider unserved); the rest stop 2-10 min. Triggered by schedule (0.083/yr) **or** when >= 3 of 10 nodes have dark signals, p = 0.5 per company, once per outage (`experiments.py` averages over every set of stalled companies instead of drawing) | Shares and durations [DOC]; 10-min and 20-h upper bounds and the dark-signal trigger [ASSUMPTION, one event: Dec 2025 SF] |

Every configuration-dependent draw (rows 7, 7b, 8) has its own random stream so it never shifts the shared draws.

### 2.3 Grid rows: depot power and dark areas

**Each minute.** `GridLink.state(minute)` collects the outages active at that minute and calls `Feeder.solve()`
(`grid_layer`), cached by outage set:

1. Topology: search outward from the substation (`energized()`) for buses cut off.
2. Restoration: try closing up to 2 of the 5 tie switches; keep layouts that stay radial (`_is_radial()`) and carry the
   restored customer load within limits (`power_flow()`: 0.95-1.05 pu, line loading <= 100%). Pick the one restoring
   the most customer load, then fewest switch operations, then highest minimum voltage.
3. Curtailment: `largest_ok()` bisects the largest share of depot load the feeder can carry. Depots re-fed by switching
   are cut first; depots that never lost power only if needed.

`update_hazards()` then applies the result:

- **0 MW** at a built depot: `_dark(node, inf, "grid")`; restored when power returns.
- **Partial MW**: `depot_rate()` gives each plugged-in AV 3.6 mi/min x min(1, available MW / (number charging x 0.108 MW)).
- `nearest_charger()` scores each depot the company may use: drive time + expected queue (vehicles ahead x 35 min / 2
  ports) + extra charging time from partial power, 35 x (1 / power share - 1).
- A road node's signals are dark if its bus is dark **after** switching.

| Row | Scenario function | Rule | Rate (/yr) |
|---|---|---|---|
| 9 Unplanned outage | `s_unplanned()` | One of 32 lines, uniform start, Exp(mean 107.3 min) [DOC] | 3.98: `calibrate_line_rate()` solves SAIFI = sum(line rate x share of load downstream) -> 0.124 per line |
| 11 Planned outage | `s_planned()` | One line, starts 08:00-10:00 [ASSUMPTION], Exp(mean 300.2 min) [DOC] | 1.37 (planned SAIFI 0.311) |
| 10 Major event day | `s_med()` | Each line fails with p = 0.10 [ASSUMPTION], each with its own lognormal duration, mean 516.9 min [DOC], sigma 1 [ASSUMPTION] | 0.37 = 0.1834 per customer [DOC] / 0.49 mean share interrupted (2,000 draws in `build_scenarios()`) |
| 12 PSPS | `s_psps()` -> `psps()` | Whole WUI zone (lines and buses) off, so switching can't re-feed it: Santa Monica, Pasadena dark; start 04:00-12:00, 24-48 h [DOC] | 0.5 = 5 LA County events [DOC] x q = 0.10 [ASSUMPTION; GAP] |

### 2.4 Dark signals (grid -> congestion)

In `cap_factor()`, a road touching a dark node keeps **0.40** of capacity (arterial) or **0.85** (freeway). For the
first 6 h half the signals run on batteries, so the factor is 1 - (1 - base) x 0.5 (0.70 / 0.925). If both ends are
dark, the lower factor applies.

Reasoning: a dark signal is an all-way stop. All-way-stop capacity is 400-1,400 veh/h for the whole intersection vs
~850 veh/h per signalized lane, roughly 0.2-0.3 for a 2x2-lane arterial crossing; 0.40 allows for officers and turn
bays [ASSUMPTION within the range]. Freeway mainlines are unsignalized; only the surface-access part of the model's
freeway roads is hit. The 50% battery share is Austin's (no LA figure). The factor enters BPR, so the extra delay
comes out of the existing congestion model.

### 2.5 Natural hazards (scenarios)

| Row | Function | Rule | Rate (/yr) | Days per event |
|---|---|---|---|---|
| 13 Wildfire, 1 road | `s_fire1()` | One of 4 WUI roads closed all day | 0.111 (column H x 8,760) | 10 (median closure 1-2 weeks [DOC]) |
| 14 Wildfire, 3 roads | `s_fire3()` | 3 of 4 WUI roads closed all day + WUI zone and Hollywood off 36 h (common-cause wind event [DOC notes]; LADWP [SRC]) | 0.016 | 1.5 |
| 15 Flood, 100-yr | `s_flood100()`, `zone_event()` | Lincoln Blvd (1-7) closed 6-24 h from a start in 00:00-18:00; floodplain bus (Playa del Rey) dark the same window | 0.008 [DOC] | 1 |
| 16 Flood, 500-yr | `s_flood500()` | 1-7, 5-7, 1-5 closed all day; floodplain zone dark 48 h (Culver City, Playa del Rey) | 0.002 [DOC] | 2 |
| 18 Earthquake | `s_quake()`, `substation_loss()` | Random start; 3-4 freeway roads closed to midnight [DOC: Northridge damaged 4]; every road x0.7 for 4 h (inspections) [ASSUMPTION]; substation lost 6-24 h [ASSUMPTION] | 0.023 = 0.0305 [DOC UCERF3] x 0.75 [ASSUMPTION; table 0.5-1.0] | 1 |

v3's independent per-depot outages (its rows 9 and 10) are **replaced** by the grid layer, so outages are now
correlated through the feeder. Row 17 is not in the table.

---

## 3. Is the AV demand a scaled-down ride-hail stream?

**Yes, with four caveats.** `python -m coupled.check_av_demand` (output in `results/av_demand_check.txt`):

- **Source.** The AV hourly profile is the NHTS 2017 `TRPTRANS = 17` column (taxi/limo incl. Uber/Lyft), 2,092
  weekday trips. Its weekend peak (22:00) lines up with TCRP Report 195, which puts LA's Uber/Lyft peak at
  Saturday 9 p.m.
- **Shape.** Over 300 simulated weekdays the generated requests match that profile (chi-square p = 0.96; largest
  hourly gap 0.16 points). A Tesla stream uses the same profile (p = 0.43), and adding it leaves Waymo's stream
  unchanged.
- **Scale.** 170 requests/day = 4.25% of human trips; AV share of VMT is 5.5% in the coupled model (target 5%
  [DOC]; slightly above v3's 5.1% because only four depots means longer drives to charge).
- **Caveats.** (a) National profile, not LA (only 193 LA trips). (b) Includes taxi/limo; SFCTA found ride-hail made
  ~12x as many trips as taxis in SF in 2016, so it is mostly ride-hail. (c) Weekend AV demand is kept at the
  weekday total, probably too low given TCRP 195; the experiments use weekdays only. (d) 2017, pre-COVID.

![AV demand](figures/fig9_av_demand_check.png)

---

## 4. How wait time and congestion are calculated

**Congestion** (`travel_time()`, v3; BPR, Bureau of Public Roads 1964):

- When a car enters a road direction, `take_next_edge()` appends the minute to that direction's entry log.
- Flow q = entries in the last 60 minutes.
- Capacity = base (30 /h freeway, 12 /h arterial, model vehicles) x `cap_factor()`.
- Travel-time index = 1 + 0.15 x (q / capacity)^4, capped at 6; travel time = free-flow minutes x that index.

**Traffic metric (headline): % change from baseline traffic** (`traffic_metric.py`):

- **Baseline traffic** = ordinary weekday (recurring congestion + everyday incidents), existing 4 depots, same seed.
- `% change = 100 x (delay in the case - baseline delay) / baseline delay`, summed over days.
- **By hour** (`results/traffic_pct_by_hour.csv`): the baseline for hour h is the day's baseline delay x that hour's
  share of LA's real delay, from the "Cost of congestion" slide (TTI Urban Mobility Report). The model's own share is
  listed beside it as a check. Dividing by the model's own hourly delay would blow up after 20:00, where it has
  almost none.
- Only trips that finish on both days are compared, and the share that can't finish is reported beside it. Per-trip
  averages alone would make a flood that cuts off Playa del Rey look like less traffic.
- Yearly value: the annual weighting below, all in % of the same baseline. 0% = baseline, negative = improvement.
- Time equivalent: 1% = 10.9 M person-hours a year over the LA urban area (1,089.6 M in 2024, same slide), or about
  2.2 M in the model region if delay is spread evenly over the urban area's 1,655 sq mi [ASSUMPTION].

Raw congestion outputs (`metrics()`), kept for checks and the ablation:

- **Human delay per trip** = mean over finished trips of (actual time - free-flow fastest time on the intact network),
  logged in `leg_done()`. It includes detours, time stuck on closed roads and waiting with no route.
- **Mean travel-time index** = mean of (actual / free-flow time) over every road entry of the day; **peak** = highest
  hourly mean.

**AV wait:**

- Requests wait in `pending`. Each minute `dispatch()` gives each request the nearest idle AV (congested drive time)
  that belongs to the same company, is not paused by a stall, and has range for pickup + trip + reaching its nearest
  usable depot + 10 mi reserve (50 mi in hand if no depot works). No assignment within 20 min = cancelled.
- **Served wait** = pickup minute - request minute (`_log_request()`).
- **Rider wait** (headline) = (sum of served waits + 20 x cancelled requests) / all requests, so a layout can't look
  better by cancelling riders. Unserved % and served-only wait are also reported, per company and for all riders.

**From days to annual numbers** (`report.py`):

- Rare rows are simulated given that they happen, then weighted:
  `annual = ordinary mean + sum_s rate_s x days_s x (scenario mean - ordinary mean) / 365` (`annualize()`).
- **Common random numbers:** a seed fixes demand and every hazard draw for every configuration, so differences
  between layouts are paired by seed (`paired()`); standard errors combine the ordinary and scenario differences
  with the same weights.
- **Runs:** placement, 7 layouts x (90 ordinary days + 25 days per scenario x 11 scenarios), plus the row-7-off and
  signals-off variants, 3,830 days; fleets, 39 configurations x (15 ordinary + 6 days x 4 scenarios), 1,521 days.

---

## 5. Results

### 5.1 Which 5th depot? **Downtown LA and Hollywood are tied**

![Ranking](figures/fig4_placement_ranking.png)

Annual-weighted rider wait with the existing four depots: **7.76 min**.

| Add a depot at | Change in rider wait (min) | 95% CI | Notes |
|---|---|---|---|
| **Downtown LA (6)** | **-0.52** (-6.6%) | ±0.21 | Tied with Hollywood in every scenario |
| **Hollywood (9)** | **-0.50** (-6.4%) | ±0.18 | |
| Mid-City (8) | -0.34 | ±0.20 | Weak grid position (bus 10) |
| Pasadena (10) | -0.27 | ±0.23 | Far end of the network and of the feeder |
| West Hollywood (3) | -0.18 | ±0.16 | |
| Playa del Rey (7) | -0.00 | ±0.10 | Next to two existing depots; adds nothing measurable |

- **Downtown vs Hollywood** (paired): -0.02 ± 0.16 min a year, and never more than 0.12 min apart (± 0.29) on any grid,
  wildfire or earthquake day. With Hollywood out of the PSPS zone, no hazard separates them in rider wait.
- **The grid side does separate them (fig 10).** Under every single-line outage, a 2-port Downtown depot keeps full power
  in 91% of cases, Hollywood in 69%, Pasadena in 47%. At 4 ports (0.43 MW) with nothing failed, Downtown gets 98% of its
  power, Hollywood 67%, Mid-City 54%, Pasadena 53%. At today's 2 ports this does not reach the riders, because chargers
  are busy only ~7% of the day; it matters if depots grow. It also rests on the placeholder bus mapping.
- **Why the east side (interpretation, not measured directly).** All four existing depots are on the Westside, so
  AVs that end trips in Hollywood, Downtown or Pasadena drive back west to charge. A depot east of Culver City
  shortens those trips; traffic also drops slightly (below), consistent with less empty AV driving.

![Heatmap](figures/fig3_placement_heatmap.png)

![Grid N-1](figures/fig10_grid_n1_sites.png)

**Traffic, % change from baseline** (definition in section 4):

![Traffic](figures/fig19_traffic_pct_change.png)

- Hazard days, existing 4 depots: earthquake +511%, wildfire 3 roads +204%, wildfire 1 road +55%, rain +55%, 500-yr
  flood +32% (20% of trips can't finish), major event day +29%, PSPS +3%, line fault within noise.
- A 5th depot cuts yearly traffic by 0.6-0.8% at Hollywood, Downtown, Pasadena or Mid-City. Their intervals overlap,
  so traffic does not separate them. West Hollywood -0.3%; Playa del Rey none.
- That 0.6-0.8% comes with AVs at ~5.7% of vehicle miles. A 900-AV fleet is closer to 0.3-0.8% of the region's miles,
  so expect a much smaller effect at today's fleet size.

### 5.2 Grid outages cause congestion

Human-driver delay per trip (min), existing 4 depots, same 25 days with and without the dark-signal coupling (row-7 off):

| Scenario | Signals ignored | Dark signals | Change |
|---|---|---|---|
| Major event day (10) | 4.83 | 6.36 | +32% |
| Earthquake (18) | 22.06 | 30.11 | +36% |
| Wildfire 3 roads + PSPS (14) | 12.21 | 14.37 | +18% |
| PSPS (12) | 4.86 | 4.99 | +3% (2 nodes dark) |
| Line fault (9), planned (11), flood 100-yr (15) | 4.85-5.12 | 4.90-5.21 | +1-2% (switching restores power) |

The 500-yr flood cuts Playa del Rey off completely: about 20% of trips never finish, and the ones that drop out differ
between the two runs, so its bar in fig 5 (+92%) should not be quoted.

These percentages depend on the assumed 0.40 arterial factor (`signal_sensitivity.py`; change on the trips that finish both
with and without dark signals, 95% CI):

| Arterial capacity left at a dark signal | Major event day | PSPS | Earthquake |
|---|---|---|---|
| 0.2 (all-way-stop literature, low) | +50% (16-89) | +5% (4-5) | +45% (31-61) |
| 0.3 (literature, high) | +40% (13-73) | +3% (3-4) | +41% (28-56) |
| **0.4 (model)** | +32% (12-57) | +3% (2-3) | +36% (24-50) |
| 0.6 | +17% (6-30) | +2% (2-3) | +26% (17-36) |

![Dark signals](figures/fig5_dark_signals.png)

![MED day](figures/fig6_timeseries_med.png)

### 5.3 Row 7 matters more than depot location on major event days

On a major event day riders wait 9.09 min without the dark-signal stall and 10.06 with it at 50%: +0.97 min, against at
most 0.53 min saved by any 5th depot. On earthquake days the stall *lowers* the average wait (17.15 -> 15.58) only because a
cancelled request counts as 20 min while a served rider can wait longer; unserved requests are the number to read there.
On PSPS days the stall no longer triggers (2 nodes dark).

### 5.4 A second fleet: shared depots beat exclusive ones

![Fleets](figures/fig7_fleets_universal_vs_exclusive.png)

Waymo 15 AVs; Tesla 5, 10 or 15 AVs with proportional demand. Annual-weighted rider wait, all riders (min):

| Tesla fleet | Tesla shares Waymo's 4 | Best exclusive (Tesla-only new depot) | Best universal (all depots shared) |
|---|---|---|---|
| 5 AVs | 9.96 | 9.86 (Downtown) | **9.39** (Downtown; Hollywood 9.47) |
| 10 AVs | 9.35 | 9.51 (Hollywood) | **8.93** (Downtown; Hollywood 9.05) |
| 15 AVs | 7.94 | 8.19 (Downtown) | **7.34** (Downtown; Hollywood 7.38) |

- **Universal beats exclusive** at the same site in all 18 site x fleet-size cases (by 0.11-1.58 min; the 95% CI excludes 0 in
  15 of them), and by 0.47-0.97 min at Downtown and Hollywood.
- **One exclusive depot is no better than none**: the best is 0.10 ± 0.32 min better than sharing Waymo's four, the rest
  are the same or worse.
- **Waymo's own riders gain clearly only in some cases.** Shared vs exclusive at Downtown / Hollywood: -0.53 / -0.49 min with 5
  Tesla AVs and -0.75 / -0.88 with 15 (CIs exclude 0), but -0.44 / +0.05 with 10 (CIs include 0).
- **Charging queues** with 15 Tesla AVs: 91 min/day at Waymo's four, 29-30 with a universal 5th depot at Downtown or
  Hollywood, 156-195 with an exclusive one there.
- **Small fleets wait regardless.** A 5-AV Tesla fleet gives its riders 15-17 min waits under every depot policy.

![Tesla site](figures/fig8_tesla_site.png)

Full tables: `results/summary.md`, `results/placement_annual.csv`, `results/placement_by_scenario.csv`,
`results/fleets_summary.csv`.

### 5.5 How many vehicles, and how many of them AVs?

100 (run twice, different days), 1,000 and 10,000 vehicles in total, each with 2-10% AVs. Ordinary weekdays, existing 4
depots, 20 days each (10 for 10,000 vehicles). `results/fleet_scale_summary.csv` has every column, `fleet_scale_runs.csv`
every day.

![Vehicle count](figures/fig20_vehicle_count.png)

| Vehicles | AVs | AVs' share of miles | Human delay (min/trip) | Change vs 0% AVs | Rider wait (min) | Unserved |
|---|---|---|---|---|---|---|
| 100 (a) | 2 -> 10 | 10 -> 35% | 0.1 -> 0.2 | noise | 25.4 -> 17.1 | 11 -> 0.4% |
| 100 (b) | 2 -> 10 | 9 -> 36% | 0.1 -> 0.2 | noise | 23.9 -> 17.2 | 14 -> 0.4% |
| 1,000 | 20 -> 100 | 8 -> 30% | 4.9 -> 6.7 | +9 -> +49% | 15.1 -> 8.1 | 0.1 -> 0% |
| 10,000 | 200 -> 1,000 | 5 -> 22% | 96 -> 97 | +0.2 -> +0.8% | 46.7 -> 41.8 | 50 -> 46% |

- **The road capacities fit about 1,000 vehicles.** 100 leaves the roads empty; 10,000 gridlocks them (the travel-time
  cap of 6x is reached almost everywhere), so AV share no longer matters there. With roads scaled to the vehicle count,
  10,000 vehicles behave like 1,000: +10% to +53% delay from 2% to 10% AVs.
- **2% of vehicles is not 2% of traffic.** An AV drives ~205-235 miles a day, a human vehicle ~51 (4 trips), so 10% AVs
  drive ~30% of the miles. The table's 5% share of VMT (Assumptions!C9) is about 1.2% of vehicles, by interpolation.
- Demand is not held constant: an AV replaces one vehicle's 4 trips but serves 11 rides, so the extra delay is from more
  trips as well as empty miles.
- Rider waits include driving inside the zone (square-root law, `fleet_scale.py`), so they are not comparable with the
  15-AV results above.

---

## Modeling limits

- **One feeder for the whole corridor.** Real depots 20 miles apart sit on different feeders and substations. The
  33-bus feeder is a placeholder; the node <-> bus table encodes relative grid strength and hazard zone only.
- **Instant switching.** Tie switching restores customers in the same minute; real manual switching takes tens of
  minutes. The line failure rate is calibrated to SCE's SAIFI of 0.904 *before* switching; after instant switching the
  feeder's customers see only 0.55, and just 10 of the 32 single-line faults darken any road node.
- **SCE indices for every node.** By our reading of the service areas, most nodes are LADWP (2024: SAIFI 0.66, CAIDI 168 min,
  vs SCE 0.88 and 112, major event days excluded [SRC: LADWP 2026]), so the model has too many outages and too short ones there.
- **Model scale.** 15 Waymo AVs, 2 ports per depot, uniform origins/destinations (section 5.5 tries 100-10,000 vehicles). The fleet was sized for no unserved
  requests on an ordinary day, so charging capacity rarely binds; that is why ordinary-day differences are small
  and grid-driven differences show up mainly in hazards.
- **Exclusive = one Tesla depot.** A real entrant would build several; the exclusive case is the "one new depot"
  constraint from the task.
- **Placeholders that drive results:** PSPS q = 0.10, the dark-signal factors, P(stall | dark signals) = 0.5,
  WUI/flood edge tags, the node <-> bus table. Change them in `config.py` / `scenarios.py`.
- **Multi-day events.** Earthquake and wildfire closures last weeks; only the first day is simulated, and the
  rest enters only through the `days` weight.
- **Cancellation counted at 20 min.** A served rider can wait longer than 20 min if the pickup drive is slow, so in
  heavily damaged scenarios (earthquake) a cancellation can score better than a very late pickup. Unserved % is
  reported alongside for that reason.
- **Midnight cutoff.** Trips unfinished at midnight and requests still open are left out of the averages. The 500-yr
  flood cuts Playa del Rey off, so only ~80% of trips finish and its per-trip delay is understated.
- **Cars already on a road** react to capacity changes (2.1) but not to flow changes after they entered.

## Sources

Outside sources used for parameters or checks (Failure Mode Table sources are on its *Sources* sheet):

- Dark signal = all-way stop: City of Toronto, *Signal power outages*; Oregon DOT, *Winter power failure*;
  Jefferson County CO 311.
- All-way-stop capacity 400-1,400 veh/h (up to ~1,900): Al-Kaisy & Doruk (2023), *Capacity at All-Way Stop Control
  Intersections: Case Study*, TRR 2677(8):148-157.
- Signal saturation headway 1.9 s (1,900 veh/h of green): HCM, via NCHRP Report (nap.edu/read/6339).
- Signal battery backup (~half of signals, up to 6 h): Austin Monitor, 8 Feb 2023.
- Dec 2025 SF outage, Waymo stalls and suspension; Jan 2026 fleet update: AP (via Star Tribune), Axios, Wards Auto; Waymo
  (2025, December 23), *Autonomously navigating the real world: lessons from the PG&E outage*,
  waymo.com/blog/2025/12/autonomously-navigating-the-real-world. (Its "more than 7,000 dark signals" is how many Waymo's
  AVs crossed, not how many signals were out; the comment in `config.py` is corrected.)
- LA ride-hail peak Saturday 9 p.m.: TCRP Research Report 195 (2018), nap.edu/24996.
- Ride-hail ~12x taxi trips in SF: SFCTA, *TNCs Today* (2017).
- No public data on a driverless Tesla fleet in LA; fleet size is a sweep.

Added Dec 26, 2026 (traffic metric, vehicle-count runs):

- LA congestion delay, 1,089,623,000 person-hours in 2024 (Table 2), and the urban area it covers, 1,655 sq mi (Exhibit 26):
  Schrank, D., L. Albert, K. Jha, and B. Eisele (2025, August). *2025 Urban Mobility Report*. Texas A&M Transportation
  Institute. static.tti.tamu.edu/tti.tamu.edu/documents/mobility-report-2025.pdf. The hourly delay shares come from meeting
  slides 2, which cite the same source's data page (mobility.tamu.edu/umr/congestion-data); the report shows them only as
  charts, so they were not checked.
- Distance to the nearest idle vehicle (square-root law): Larson, R. C. and A. R. Odoni (1981). *Urban Operations Research*,
  ch. 3. Prentice-Hall. web.mit.edu/urban_or_book/www/book
- Chargers per AV, 36 chargers for 500-1,000 vehicles at Avomo's Austin depot (trade site quoting a site visit, not a primary
  source): AVFleetTech (2026a, May 18). *The utility interconnection bottleneck*.
  avfleettech.com/utility-interconnection-bottleneck-av-fleet

Added Dec 26, 2026 (deck settings):

- 2.0 mi/kWh: 50-60 kWh/100 mi estimated for Waymo's I-Pace, eletric-vehicles.com/waymo/waymos-retrofitted-robotaxis-guzzle-several-times-tesla-cybercabs-energy (news
  site, not a Waymo figure).
- LADWP runs no proactive PSPS: California Assembly Utilities & Energy Committee background, autl.assembly.ca.gov/media/1233.
  LADWP cut power in the January 2025 fire areas: S&P Global (Jan 8, 2025); APPA, publicpower.org/node/24837. Both from the
  deck's source slide, not re-read here.
- LADWP reliability, 2024: LADWP (2026, June). *2025-26 Power Infrastructure Plan*. ladwp.com/sites/default/files/2026-06/
  2025-26%20Power%20Infrastructure%20Plan.pdf
