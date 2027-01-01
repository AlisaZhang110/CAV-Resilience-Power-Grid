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

**Model changed on Dec 26, 2026.** What is different from the version before it (commit 6f6038a, the Dec 18 deck's settings):

| # | Before | Now |
|---|---|---|
| 1 | When 3 or more nodes were dark, each operator stalled with a 50% chance | A queue for the operator's remote-assistance agents, calibrated to San Francisco, Dec 20, 2025 (section 1) |
| 2 | Tie switches closed in the same minute as the fault | They close 1 h after it, and repair times are set so that each utility's published outage length comes out |
| 3 | One feeder for all ten nodes, with SCE's outage rates | One feeder per utility (LADWP, SCE, PWP), each with its own rates |
| 4 | Mean wait, where a cancelled ride counted 20 min but a served one could count more | % of riders picked up within 20 min; mean wait capped at 20 min |
| 5 | Only the day of the event | Also four days in a row: service lost, and hours until it is back (section 5.3) |
| 6 | One number for the delay from dark signals | A range, for an arterial capacity factor of 0.2-0.4 |
| 7 | 25 days per hazard, 90 ordinary days | 100 and 200 |
| 8 | Scale not stated | Stated in *Modeling limits* and in the parameter table |

On ordinary, rain and one-road wildfire days the two versions give identical days (980 of 980 compared; the rain settings changed later, see below).

![Coupling](figures/fig1_architecture.png)

---

## The three scenarios of the paper (Jan 1, 2027)

How to rerun them, step by step: [`../REPLICATE.md`](../REPLICATE.md). Every table and number: `results/paper_results.md`. Use those numbers in
the paper; the sections below describe the model and the earlier studies, in which 1 model AV stood for about 60 real ones.

The main measure is **congestion**: the delay of human drivers compared with an ordinary weekday of fleet A with the four existing depots, in %
of that weekday's delay ("points"). Riders picked up within 20 min are the second measure.

1. **Resilience under multiple hazards** (fleet A, 900 AVs, the four existing depots). On the day, an earthquake adds 623% delay, a three-road wildfire
   232%, a storm 58%. Over a year, traffic incidents (18% of weekday delay) and rain (5.2 points) matter more. When only the grid fails, dark signals
   cause most of the delay; when roads also close, the closures do.
2. **Where to add a depot** (fleet A). Downtown, Hollywood and Mid-City cannot be told apart (-0.63 to -0.65 points a year).
3. **Depot sharing as fleets enter:** B (500 AVs), then C (50), six depots. Letting every fleet use every depot lowers congestion by 1.5 points a year with
   A and B and 1.7 with all three. Sharing only among the newcomers gives 0.4.

![Recovery](figures/paper_fig3_recovery.png)

What differs from the main model: 1 model AV = 10 real ones (road capacity and car trips scaled to match); 30 chargers per depot, where the
main model's 2 stood for 120; agent time per request calibrated again at this scale (4.1 min). Days: 40 ordinary and 20 per event; 30 per event
for the four-day runs; 60 storms and 200 ordinary days for the robustness and incident runs.

`results/paper_scenarios.md` and `paper_resilience_runs.csv` hold the same runs with riders on time as the measure (`python -m coupled.paper_scenarios report`).

## Quick start

```bash
pip install -r ../requirements.txt
cd ..                                            # repo root
export PYTHONPATH=.
python -m coupled.check_av_demand                # is AV demand a scaled-down ride-hail stream?
python -m coupled.calibrate_row8                 # row 8 probability       (already set in config.py)
python -m coupled.calibrate_outages              # line repair times       (already set)
python -m coupled.calibrate_ra                   # agent time per request  (already set)
python -m coupled.experiments all                # placement, fleets, sensitivity, ablation, mapping
python -m coupled.resilience                     # four-day runs
python -m coupled.report                         # tables -> results/, figures -> figures/
python -m coupled.parameter_table template.docx  # parameter table and detailed diagram in the paper's Word format
```

Everything together is about 36,000 simulated days: about 2 h on 2 cores with PyPy for the traffic part
(`export CAV_SIM_PYTHON=/path/to/pypy3`, networkx installed), several hours without. PyPy gives the same numbers.

| File | What it is |
|---|---|
| `config.py` | Every assumption: depots, node <-> bus table, utilities, hazard zones, dark-signal factors, remote assistance, fleets |
| `scenarios.py` | Hazard layer: Failure Mode Table rows -> the events of one simulated day, with annual rates |
| `grid_link.py` | Solves the grid for a day: dark nodes and depot power by minute, one feeder per utility, switching delay |
| `sim.py` | `CoupledSim`: traffic v3 + grid states + several fleets + remote assistance + the new failure modes |
| `sim_worker.py` | Runs `sim.py` in a separate process (any Python or PyPy) |
| `experiments.py` | Placement, two fleets, remote-assistance sensitivity, coupling ablation, bus-mapping sensitivity |
| `resilience.py` | Four-day runs: service lost after an event, time to recover |
| `paper_scenarios.py`, `paper_checks.py` | The runs of the paper: the three scenarios; recovery, traffic incidents and robustness tests |
| `paper_results.py`, `paper_figures.py` | Every table and number of the paper, and its Figures 1-4, from the run files |
| `report.py`, `traffic_metric.py` | Annual weighting, paired differences, traffic metric, figures, `results/summary.md` |
| `calibrate_outages.py`, `calibrate_ra.py`, `calibrate_row8.py` | The three calibrations |
| `model_diagram.py`, `parameter_table.py` | A detailed model diagram and the table of every parameter, with values read from the code |
| `fleet_scale.py`, `grid_coupling_studies.py`, `hazard_contributions.py`, `feeder_sensitivity.py` | Earlier studies, not moved to the new model (each says so at the top) |
| `check_av_demand.py` | The AV demand check |
| `results/` | One row per simulated day (`*_runs.csv`) and the summaries |
| `figures/` | Everything below, at 180 dpi for slides |

---

## 1. How the layers are coupled

### Depot <-> bus table

Every road node gets a feeder bus. The bus powers that node's depot (if built) **and** its traffic signals.
Each utility has its own copy of the IEEE 33-bus feeder, so a fault at one utility cannot darken another's nodes; one feeder
per utility is an **[ASSUMPTION]**. The feeder has no geography, so the mapping is an **[ASSUMPTION]** chosen to put each node on the
placeholder hazard zone that matches its real exposure:

| Node | Utility | Bus | Feeder position | Hazard zone |
|---|---|---|---|---|
| 1 Santa Monica (existing) | SCE | 21 | upper lateral, strong | WUI / PSPS (SCE; Palisades edge) |
| 2 Sawtelle (existing) | LADWP | 3 | trunk | — |
| 3 West Hollywood | SCE | 7 | main feeder, mid | — |
| 4 LAX (existing) | LADWP | 26 | lower lateral | — |
| 5 Culver City (existing) | SCE | 22 | lateral 2 | 500-yr floodplain (Ballona Creek) |
| 6 Downtown LA | LADWP | 2 | trunk, next to the substation | — |
| 7 Playa del Rey | LADWP | 23 | lateral 2 | 100-yr floodplain (Ballona wetlands) |
| 8 Mid-City | LADWP | 10 | main feeder, weak | — |
| 9 Hollywood | LADWP | 28 | lower lateral, just upstream of the WUI zone | dark on 3-road wildfire days only (LADWP) |
| 10 Pasadena | PWP | 32 | end of lower lateral, weakest | WUI / PSPS (PWP; San Gabriel foothills) |

A PSPS darkens 2 nodes, Santa Monica and Pasadena; row 12 defines it as >= 3. Hollywood is served by LADWP, which runs no
proactive PSPS, but LADWP did cut power in the January 2025 fire areas, so Hollywood goes dark on 3-road wildfire days.

![Network](figures/fig2_network.png)

### Outages: rates, repair and switching

| Utility | Interruptions per customer-year | Minutes per interruption | Mean line repair time (calibrated) |
|---|---|---|---|
| LADWP [SRC: LADWP 2026, year 2024] | 0.66 | 168 | 242 min |
| SCE [DOC row 9, 2016-2025] | 0.90 | 107 | 145 min |
| PWP [SRC: EIA-861, 2022-2025] | 0.38 | 96 | 127 min |

- A fault darkens everything downstream at once. **One hour later** [SRC: Allan et al. 1991] up to two tie switches close and
  re-feed what they can. Planned work and PSPS are switched in advance, so they have no such hour.
- Utilities count every interruption longer than 5 minutes, so fault rates are matched to the published frequency *before*
  switching. Repair times are then set so that the average interruption, including customers switched back after an hour, has
  the published length (`calibrate_outages.py`; check in `results/outage_calibration.csv`).
- Storms (major event days) hit all three feeders on the same day, at SCE's rate and duration [ASSUMPTION for LADWP and PWP].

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

When a node's bus is dark, its traffic signals are dark (from the first minute, until switching or repair). A dark signal is legally an all-way
stop [SRC: Toronto, ODOT and Jefferson County guidance]. Every edge touching that node gets a capacity factor:

| Edge class | Factor | Basis |
|---|---|---|
| Arterial | x 0.40 | Signalized lane ~1,900 veh/h of green x g/C 0.45 ~ 850 veh/h/lane [SRC: HCM via NCHRP]; an all-way stop moves 400-1,400 veh/h for the **whole intersection** [SRC: Al-Kaisy & Doruk 2023]. For two 2-lane arterials that is ~0.2-0.3; 0.40 allows for officers and turn bays [ASSUMPTION within the range] |
| Freeway | x 0.85 | Mainline is unaffected; the model's freeway edges include surface access (v3 README) [ASSUMPTION] |
| Battery backup | first 6 h: half the loss | [ASSUMPTION] half the signals; no LA figure found (GAP). 6 h: Texas asks for 4 h of full operation and 2 h of flashing [SRC: Zhao et al. 2015] |

The factor multiplies the edge's BPR capacity, so the extra delay comes out of the existing congestion model with
no separate rule. Switching it off (`signals=False`) gives the uncoupled comparison in fig 5.

### Grid -> fleet: dark signals and the remote-assistance queue

In the 20 Dec 2025 San Francisco outage, Waymo's AVs treated dark signals as four-way stops but sometimes asked a remote
agent to confirm. Requests piled up from about 5 pm, AVs stopped in their lanes while waiting, and the service was suspended
at about 5:55 pm until the next day [SRC: Waymo CPUC filing 2026]. The model does the same thing:

1. **Requests.** An AV entering a road next to a dark node crosses (arterial miles / 0.32 mi) dark signals [SRC: LADOT 2016,
   signals per square mile]; half of them still work for the first 6 h. It asks for help at 0.23 of them [SRC: 1,593 stops
   of 2 min or more per 7,000 signals crossed; rough].
2. **Agents.** 70 per 3,000 AVs [SRC: Waymo letter 2026], so 0.35 for the 15 model AVs. Every minute,
   `backlog = max(0, backlog + requests in the last hour x 2.7 min / 60 - agents)`; the wait is backlog / agents.
3. **Stops.** The AV waits in its lane, which keeps 0.35-0.78 of its capacity [DOC Lindley]. After 4% of the waits of 2 min
   or more it has to be fetched by hand (60-120 min) [DOC] and is back 12 h later [ASSUMPTION].
4. **Suspension.** When waits have been 2 min or more for 55 min in a row (5 pm to 5:55 pm), the operator stops taking
   requests for 6-20 h [DOC].

**Calibration** (`calibrate_ra.py`, `results/ra_calibration.csv`): the 2.7 minutes of agent time per request are the one free
number. They make a replay of that day (3 of 10 nodes dark from noon to 11 pm) suspend the service at 5:55 pm in the median.
The check is the number of long stops per AV: the model gives **0.8, Waymo reported 1.9**. No value reaches 1.9, because a
longer queue also ends the service sooner; Waymo's count also includes stops with other causes. So the model probably
understates how often AVs block lanes. It rests on one event, and Waymo has changed its software since.

---

## 2. Failure modes: how each one is implemented

Function names below are methods of `CoupledSim` (`sim.py`) unless marked `v3` (inherited unchanged from
`traffic/v3_time_of_day/av_traffic_sim_tod.py`), `scenarios.py`, or `grid_layer`.

### 2.0 The loop

One simulated day is `CoupledSim(...).run()`, which calls `step()` 1,440 times (one per minute). Each minute:

1. Roll the flow window: each road direction's entry log keeps only the last 60 minutes.
2. `update_hazards()`: grid state first, then v3's hazard rows (`super().update_hazards()`, which also expires old
   events), then rows 3 / 6. Then `update_agents()`: the remote-assistance queue.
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
leaves 0.35 of capacity. Stopped AVs are the exception: they are bottlenecks in series, so only the worst one counts.

**Cars already on a road when its capacity changes.** A car's time on a road is set when it enters, from BPR at the
flow it entered with. If the road's capacity factor changes while the car is on it (incident, dark signals, cut
lifted), `_rescale_for_capacity()` multiplies its remaining time by TTI(new factor) / TTI(old factor) at that entry
flow (`_tti()`); `take_next_edge()` stores the entry flow and factor. Flow changes alone do not touch cars already on
the road (as in v3). A closure still stops the car outright.

### 2.2 Rows sampled inside every simulated day

All use the same rate conversion: lambda per hour = column H [DOC] x 24 x (that hour's share of the day's human VMT for
human-caused rows, or of AV trips for AV-caused rows) x 1.71 on a rain day; probability in a minute =
1 - exp(-lambda / 60). The x24 weighting keeps the daily total equal to the table's rate while putting events where the
traffic is.

| Row | Functions | Rule | Reasoning |
|---|---|---|---|
| 1, 4 Incident, capacity cut (human / AV) | `Sim.update_hazards()` (v3), `sample_reduce_event()` | Rate H split over all 17 roads; one direction (50/50); 15-24 min; 10.3% in a travel lane keep 0.35-0.78 of capacity, the rest keep 0.81-0.99 | Duration from LA FSP on-scene time [DOC]; lane share [DOC Assumptions!C32]; factors [DOC Lindley]. Uniform shapes [ASSUMPTION] |
| 2, 5 Incident, road closed (human / AV) | `Sim.update_hazards()`, `sample_block_duration()`, `_block()` | Freeway roads only, both directions, N(60, 20) min clipped to 30-120 | Table applies these rows to freeways [DOC]; duration from v2 |
| 3, 6 Major incident, >= 3 roads | `update_hazards()` (own stream `r3`) | Rate H region-wide (row 3 timed by human VMT, row 6 by AV trips). One random road closed for N(3.3 h, 0.8) clipped to 2-5.6 h; two roads sharing a node with it cut to 0.35-0.78, both directions, for the same time | Table's definition ">= 3 roads, closure / diversion"; 3.3 h Caltrans mean [DOC]; spread and diversion factor [ASSUMPTION]. The table calls this rate an upper bound (~1 event per 5 days) |
| 1b Rain day | `Params.rain_day`, `cap_factor()` | Scenario, roads only: every road x0.89; rows 1-6 x1.71, all day | x0.89: FHWA study of freeway traffic in rain (Hranac et al. 2006); x1.71: meta-analysis of crash rates (Qiu & Nixon 2008), applied to all incidents [ASSUMPTION] |
| 1c Recurring congestion | `travel_time()` (v3) | Not an event: BPR + hourly demand | — |
| 7b Battery depletion | `advance()`, `_strand_on_edge()` (stream `r_7b`) | Each minute, an AV's energy used so far on the road = miles x share of the traversal done. If that reaches its remaining range, it stops **on that road**, any rider is logged unserved, and the road direction is cut to 0.35-0.78 for 30-60 min | Table: stuck in lane until towed; AAA 30-60 min [DOC]. Rare, because dispatch refuses trips the AV can't finish with a 10-mi reserve |
| 8 AV obstructs clearance | `_log_event()` (stream `r_amp`) | When a row 1, 2 or 3 incident starts on a road with an AV driving on it: with p = 0.000184, +5 / +15 / +30 min. A row-3 extension also extends its two diversion roads | Table: multiplier on clearance when an AV is present [DOC]. `calibrate_row8.py`: 37.9 incidents/day start with an AV present, so p = 0.17 x 15 / (365 x 37.9) gives 0.17 obstructions per AV-year [DOC SFFD] |
| 7 Fleet-wide stall | `start_stall()` (stream `r_stall`), scenario `s_stall()`; from dark signals: `cross_dark_signals()`, `update_agents()` (stream `r_ra`) | On its own (0.083/yr): dispatch paused 6-20 h; ~3% of the moving AVs stall 60-120 min, cut their lane to 0.35-0.78, then leave service; the rest stop 2-10 min. From dark signals: the queue in section 1 | Shares and durations [DOC]; 10-min and 20-h upper bounds [ASSUMPTION]; queue: section 1 |

Every configuration-dependent draw (rows 7, 7b, 8) has its own random stream so it never shifts the shared draws.

### 2.3 Grid rows: depot power and dark areas

**Before the day starts**, `solve_grid()` (`grid_link.py`) splits it at every moment an outage starts, ends or can be switched,
and calls `Feeder.solve()` (`grid_layer`) once per utility and interval:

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
- A road node's signals are dark whenever its bus is dark, so also in the hour before switching.

| Row | Scenario function | Rule | Rate (/yr) |
|---|---|---|---|
| 9 Unplanned outage | `s_unplanned()` | One of 32 lines of one utility's feeder (chosen by its fault rate), uniform start, exponential repair | 8.56 on the three feeders: SAIFI = sum(line rate x share of load downstream) |
| 11 Planned outage | `s_planned()` | One line, starts 08:00-10:00 [ASSUMPTION], Exp(mean 300.2 min) [DOC], switched beforehand | 6.75 on the three feeders (0.311 per customer *after* switching) |
| 10 Major event day | `s_med()` | On every feeder, each line fails with p = 0.10 [ASSUMPTION], each with its own lognormal repair, mean 660 min (calibrated to 516.9 min per interruption [DOC]), sigma 1 [ASSUMPTION] | 0.37 = 0.1834 per customer [DOC] / 0.49 mean share interrupted (2,000 draws in `build_scenarios()`) |
| 12 PSPS | `s_psps()` -> `psps()` | Whole WUI zone (lines and buses) of SCE and PWP off, so switching can't re-feed it: Santa Monica, Pasadena dark; start 04:00-12:00, 24-48 h [DOC] | 0.5 = 5 LA County events [DOC] x q = 0.10 [ASSUMPTION; GAP] |

### 2.4 Dark signals (grid -> congestion)

In `cap_factor()`, a road touching a dark node keeps **0.40** of capacity (arterial) or **0.85** (freeway). For the
first 6 h half the signals run on batteries, so the factor is 1 - (1 - base) x 0.5 (0.70 / 0.925). If both ends are
dark, the lower factor applies.

Reasoning: a dark signal is an all-way stop. All-way-stop capacity is 400-1,400 veh/h for the whole intersection vs
~850 veh/h per signalized lane, roughly 0.2-0.3 for a 2x2-lane arterial crossing; 0.40 allows for officers and turn
bays [ASSUMPTION within the range]. Freeway mainlines are unsignalized; only the surface-access part of the model's
freeway roads is hit. The 50% battery share is an assumption (no LA figure), and it matters: on storm days 60% of riders are on time if no signal has a battery, 67% with half, 79% if all do (60 storms each). The factor enters BPR, so the extra delay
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
- **On time** (headline) = requests picked up within 20 minutes / all requests. Requests of the last 20 minutes are left out.
- **Rider wait** = mean of min(wait, 20), with 20 for a request that is never picked up. Until Dec 26, 2026 a served wait was not
  capped, so an earthquake day with *more* cancellations showed a *shorter* wait. The old number is kept as `wait_uncapped`.

**Resilience** (`resilience.py`), after Bruneau et al. (2003): four weekdays with the event on the first, next to the same four
without it. Q = on-time pickups with / without the event, by hour since it started. Service lost = sum over 72 h of (1 - Q), in
hours of full service. Recovery = hours until the 3-hour average of Q is back at 90% for good.

**From days to annual numbers** (`report.py`):

- Rare rows are simulated given that they happen, then weighted:
  `annual = ordinary mean + sum_s rate_s x days_s x (scenario mean - ordinary mean) / 365` (`annualize()`).
- **Common random numbers:** a seed fixes demand and every hazard draw for every configuration, so differences
  between layouts are paired by seed (`paired()`); standard errors combine the ordinary and scenario differences
  with the same weights.
- **Runs:** placement 7 layouts x (200 ordinary days + 100 days x 11 scenarios) + 3,200 days of variants = 12,300;
  ablation 3,300; two fleets 39 configurations x (40 + 20 x 4) = 4,680; remote assistance 2,400; resilience 2,100 runs of
  four days; bus mapping 5,040.

---

## 5. Results

Tables: `results/summary.md`. "On time" = picked up within 20 minutes of asking. ± and brackets are 95% intervals.

### 5.1 Which 5th depot? **Downtown LA and Hollywood, tied**

![Ranking](figures/fig4_placement_ranking.png)

Over a year, 88.9% of riders are on time with the existing four depots.

| Add a depot at | Riders on time (points) | Mean wait (min) | Drivers' delay (% of baseline) |
|---|---|---|---|
| **Hollywood (9)** | **+1.39** ± 0.32 | -0.27 ± 0.08 | -0.63 |
| **Downtown LA (6)** | **+1.28** ± 0.34 | -0.30 ± 0.08 | -0.68 |
| Pasadena (10) | +0.63 ± 0.38 | -0.04 ± 0.10 | -0.61 |
| Mid-City (8) | +0.50 ± 0.34 | -0.12 ± 0.08 | -0.61 |
| West Hollywood (3) | +0.25 ± 0.33 | -0.06 ± 0.08 | -0.18 |
| Playa del Rey (7) | -0.03 ± 0.20 | -0.02 ± 0.04 | -0.03 |

- **Downtown minus Hollywood**, paired by day: -0.08 ± 0.26 points on time, -0.04 ± 0.07 min of wait.
- **It is an everyday gain, not a hazard gain.** Riders on time rise by 1.3-1.4 points on an ordinary day and by about as much on a
  storm day (1.4-1.6), but by -0.7 to +0.9 on PSPS, 3-road wildfire and earthquake days, where the service is suspended or
  roads are closed. A 5th depot does not speed up recovery either (5.4).
- **Grid strength still favors Downtown (fig 10).** After switching, a 2-charger depot keeps full power under 91% of single-line
  outages Downtown, 72% in Hollywood and 66% in Pasadena. This does not reach riders today, because chargers are busy
  only ~7% of the day; it would matter for bigger depots. It rests on the placeholder bus table.
- **Why the east side (interpretation).** The four existing depots are on the Westside, so AVs that end trips in Hollywood,
  Downtown or Pasadena drive back west to charge.

![Heatmap](figures/fig3_placement_heatmap.png)

![Grid N-1](figures/fig10_grid_n1_sites.png)

**Traffic, % change from baseline** (definition in section 4):

![Traffic](figures/fig19_traffic_pct_change.png)

- Hazard days, existing 4 depots: earthquake +678% [575, 778], wildfire 3 roads +168% (11% of trips can't finish), wildfire 1 road
  +62%, rain +57%, major event day +31% [22, 41], 500-yr flood +27% (20% can't finish), PSPS +3%.
- A 5th depot cuts yearly traffic by 0.6-0.7% at Downtown, Hollywood, Mid-City or Pasadena; the four intervals overlap. That is with
  AVs at ~5.7% of vehicle miles, so expect much less at today's fleet sizes.

### 5.2 Dark signals slow drivers: report a range

![Dark signals](figures/fig5_dark_signals.png)

Delay added by dark signals, against the same day with working signals. The factor is the share of an arterial's capacity that is
left; all-way-stop capacity in the literature gives 0.2-0.3, and the model's 0.4 is the cautious end.

| Day | 0.4 (model) | 0.3 | 0.2 |
|---|---|---|---|
| Earthquake | +45% (38-51) | +50% | +55% (48-64) |
| Major event day | +31% (21-41) | +40% | +50% (33-69) |
| Wildfire 3 roads + PSPS | +13% (12-16) | +18% | +23% (20-26) |
| PSPS | +3% (3-4) | +5% | +7% (6-7) |
| Line fault, planned outage, 100-yr flood | +2 to +3% | +2 to +3% | +2 to +4% |

The 500-yr flood is left out: it cuts Playa del Rey off, and which trips then finish differs between the cases.

### 5.3 What hurts riders is the AVs stopping, not the depots losing power

All eight on/off combinations of the grid's three routes, existing 4 depots (Shapley shares, `results/ablation_shapley.csv`):

| Day | Riders on time without the grid outage | with it | through depot power | through slower roads | through AVs stopping and the service being suspended |
|---|---|---|---|---|---|
| Major event day | 89.8% | 68.1% | 0.0 | -1.6 | **-20.1** |
| PSPS | 89.8% | 82.0% | -0.1 | +0.4 | **-8.1** |
| Wildfire 3 roads + PSPS | 70.6% | 48.3% | -0.1 | +0.9 | **-23.2** |
| Earthquake | 62.1% | 45.7% | -2.5 | -2.8 | **-11.0** |

Drivers' delay is the other way round: nearly all of it comes through slower roads.

**This rests on one calibrated number.** Riders on time (%) if agents need more or less time per request:

| Day | AVs never ask | half | **model (2.7 min)** | double |
|---|---|---|---|---|
| Major event day | 85.6 | 74.5 | **66.4** | 57.1 |
| PSPS | 89.5 | 89.5 | **82.4** | 54.1 |
| Wildfire 3 roads + PSPS | 67.7 | 65.0 | **50.0** | 27.7 |
| Earthquake | 57.0 | 49.7 | **48.8** | 47.9 |

(50 days each, so the model column differs slightly from the 100-day table above.) Say in any write-up that the result is
conditional on AVs behaving as they did in December 2025; if the software fix works, the first column applies.

### 5.4 Resilience: service lost and time to recover

![Resilience](figures/fig21_resilience.png)

Existing 4 depots, 100 events each, 72 h after the event starts (definition in section 4):

| Event | Service lost (h of full service) | Lowest point (% of normal) | Back at 90% after |
|---|---|---|---|
| Line fault | 0.5 (0-1.2) | 95 | never below 90% |
| Major event day | 9.0 (6.9-11.2) | 53 | 27 h (20-41) |
| PSPS | 10.0 (8.3-11.9) | 65 | 48 h (45-51) |
| Fleet connectivity loss | 13.0 (12.0-13.9) | 0 | 18 h (17-19) |
| Wildfire 3 roads + PSPS | 27.1 (24.8-29.3) | 38 | not within 72 h |
| Earthquake | 46.8 (45.3-48.2) | 1 | not within 72 h |

- **A 5th depot does not make the service more resilient.** With Downtown or Hollywood added, the service lost changes by -0.5 to
  +1.1 h, and no reduction is distinguishable from 0.
- PSPS and wildfire curves dip twice: the outage lasts more than a day, and the operator can suspend the service again on day two.
- After the wildfire and the earthquake the closed roads stay closed, which is why the service levels off below 90%.

### 5.5 A second operator: sharing depots beats separating them

![Fleets](figures/fig7_fleets_shared_vs_exclusive.png)

Operator 1 has 15 AVs; operator 2 has 5, 10 or 15 with proportional demand. *Shared*: both use every depot. *Exclusive*: operator 2
uses only the new depot, operator 1 only the existing four.

- **Sharing is better for riders as a whole in all 18 cases** (6 sites x 3 fleet sizes): +0.3 to +4.3 points on time; the interval
  excludes 0 in 16. At Downtown and Hollywood: +0.8 to +2.3 points.
- **Most of the gain goes to operator 2's riders**: +0.5 to +7.7 points, clear in 15 of 18. **Operator 1's riders** gain clearly in
  4 of 18 (Hollywood with 5 or 15 AVs; Downtown and Pasadena with 15), lose clearly in 1 (Playa del Rey with 10), and the other 13
  are not distinguishable from 0.
- **An exclusive new depot is no better than no new depot.** For riders as a whole it is within noise of simply sharing the four
  existing depots or worse, in all 18 cases.
- A 5-AV fleet serves its riders poorly under any depot policy (62-68% on time).

### 5.6 Does the bus table matter?

Hardly. Six random node -> bus tables (each keeps the hazard zones) give the same yearly gains to within 0.1 point, and Hollywood and
Downtown stay on top in all six (`results/mapping_sensitivity.csv`; 15 days per outage scenario). The reason is 5.1: the gain comes from
ordinary days, which do not depend on the grid.

### 5.7 How many vehicles, and how many of them AVs?

100 (run twice, different days), 1,000 and 10,000 vehicles in total, each with 2-10% AVs. Ordinary weekdays, existing 4
depots, 20 days each (10 for 10,000 vehicles). Run on the version before Dec 26's model changes, which leave ordinary days unchanged; waits here
are not capped at 20 min. `results/fleet_scale_summary.csv` has every column, `fleet_scale_runs.csv`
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

- **One feeder per utility.** Real depots 20 miles apart sit on different feeders and substations even within LADWP. Faults
  therefore hit LADWP's six nodes together more than they really would. The feeder is a test case, not an LA circuit.
- **Remote assistance is calibrated to one event** (San Francisco, Dec 20, 2025), and it decides how much service is lost on outage
  days (5.3). The model gives 0.8 long stops per AV where Waymo reported 1.9. Its agents-per-AV figure is worldwide.
- **Scale.** 15 AVs, 4,000 driver trips a day and 2 chargers per depot stand for a region with millions of trips: one model vehicle
  is about 300-900 real ones. Chargers are busy only ~7% of the day, so **the model cannot show a shortage of charging**, and depot
  outages look harmless for that reason too. Use it to compare layouts, not to size depots or forecast waits.
- **Exclusive = one new depot.** A real entrant would build several; the exclusive case is the "one new depot"
  constraint from the task.
- **Placeholders that drive results:** remote-assistance time, PSPS q = 0.10, the dark-signal factors, WUI/flood edge tags, the
  node <-> bus table. Change them in `config.py` / `scenarios.py`.
- **Multi-day events.** The yearly averages use the first day of an event and weight it by its days of impact. Section 5.4 follows
  events for three days, with closed roads staying closed.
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

- 2.0 mi/kWh: see Jan 1, 2027 below.
- LADWP runs no proactive PSPS: California Assembly Utilities & Energy Committee background, autl.assembly.ca.gov/media/1233.
  LADWP cut power in the January 2025 fire areas: S&P Global (Jan 8, 2025); APPA, publicpower.org/node/24837. Both from the
  deck's source slide, not re-read here.
- LADWP reliability, 2024: LADWP (2026, June). *2025-26 Power Infrastructure Plan*. ladwp.com/sites/default/files/2026-06/
  2025-26%20Power%20Infrastructure%20Plan.pdf

Added Dec 26, 2026 (model changes 1-8):

- Remote-assistance queue: Waymo (2026, January 30), response to the CPUC on the Dec 20, 2025 outage (829 AVs, 1,593 stops of 2 min or
  more, >96% resolved without retrieval; requests surged ~5 pm, service suspended ~5:55 pm),
  docs.cpuc.ca.gov/PublishedDocs/Efile/G000/M597/K305/597305739.PDF. Waymo (2026, February 17), letter to Sen. Markey (~70 agents on
  duty, >3,000 vehicles), storage.googleapis.com/waymo-prod-cdn/uploads/680a27f89a3aae48977db655a5f45005-Sen._Markey_RA_Letter_Waymo__Response.pdf.
- Signals per square mile: LADOT (2016), *Signal Synchronization Fact Sheet* (4,689 signalized intersections),
  ladot.lacity.gov/sites/default/files/documents/ladot-atsac-signals-_-fact-sheet-2-14-2016.pdf; City of LA land area, 2020 Census.
- 1 h switching time: Allan, R. N., R. Billinton, I. Sjarief, L. Goel, and K. S. So (1991). A reliability test system for educational
  purposes - basic distribution system data and results. *IEEE Transactions on Power Systems* 6(2), 813-820. The paper itself was not
  opened; the value was read in papers that use its data (ieeexplore.ieee.org/document/9028779, "one hour").
- PWP reliability, 2022-2025: EIA Form 861, read through hazardnow.com/electric-utilities/provider/14534 (a third-party copy; check against EIA's own file before citing).
- Resilience measure: Bruneau, M., et al. (2003). A framework to quantitatively assess and enhance the seismic resilience of
  communities. *Earthquake Spectra* 19(4), 733-752.
- `data/Failure_Mode_Table.xlsx`, row 7, still says the outage "darken[ed] >7,000 signals". Waymo's figure is signals *crossed by its AVs*.

Added Jan 1, 2027 (better sources for the parameters). The two rain values changed and the 700 rain days were rerun; the other
entries give the same values from a stronger source:

- Rain, capacity x0.89 (was x0.92, assumed): Hranac, R., E. Sterzin, D. Krechmer, H. Rakha, and M. Farzaneh (2006). *Empirical Studies
  on Traffic Flow in Inclement Weather*. FHWA-HOP-07-073. 10-11% less capacity, whatever the intensity (freeways in Minneapolis-St. Paul,
  Baltimore and Seattle). ops.fhwa.dot.gov/publications/weatherempirical
- Rain, incidents x1.71 (was x2.33, one 1995 study of I-880): Qiu, L. and W. A. Nixon (2008). Effects of adverse weather on traffic
  crashes: Systematic review and meta-analysis. *Transportation Research Record* 2055, 139-146. doi.org/10.3141/2055-16
- Energy use 2.0 mi/kWh (was a news site): EPA rating of the 2021 Jaguar I-PACE, 44 kWh/100 mi = 2.27 mi/kWh (fueleconomy.gov), less the
  10-15% of range that automation costs in city driving (Mohan et al. 2020, *Nature Energy* 5, 543-549, doi.org/10.1038/s41560-020-0644-3)
  = 1.9-2.0 mi/kWh.
- Road capacity left at an incident (was Lindley 1986): *Highway Capacity Manual 2010*, Exhibit 10-17, as reprinted in FHWA-HOP-13-042, Table 40.
- Freeway delay used for calibration (was the 2022 Q1 report): Caltrans (2025, January). *District 7 Mobility Performance Report, 2024 Q4*:
  24.7 million vehicle-hours over 9 billion miles = 0.165 min/mile (the capacities were fitted to 0.16).
- Signal battery time: Zhao, M., A. Sharma, E. Smaglik, and T. Overman (2015). *Transportation Research Record* 2488, 53-61.
  doi.org/10.3141/2488-06
- AVs in the way of responders, 55 reports by Aug 7, 2023 (was Mission Local): City and County of San Francisco (2023, September 11),
  application for rehearing of CPUC Resolution TL-19145. The fleet size behind "per AV-year" (about 550) still comes from the press.
- Earthquake rate: Field, E. H. and 2014 WGCEP (2015). USGS Fact Sheet 2015-3009. doi.org/10.3133/fs20153009
- AV crash rates relative to drivers: Kusano et al. (2025), *Traffic Injury Prevention* 26(sup1), doi.org/10.1080/15389588.2025.2499887. The
  ratio for freeway closures (0.376) is from Waymo's Safety Impact Hub (Los Angeles, data through March 2026), not from that paper.
- Still weak, to replace or confirm by hand: SigAlert counts (CHP data, published by Crosstown, USC, 2019); PWP outages (EIA-861, above);
  rain days (NOAA normals, read on a secondary page); county crash count (TIMS, needs a login); share of signals with a battery (no source).
- Chargers per depot (30): Voltera (2026, December 10), *Voltera Opens 12 Charging Hubs for Electric Ride-Hail and Robotaxi Fleets in 2026*
  (822 stalls at 26 sites, more than 86 MW; 59 stalls at its Los Angeles hub). A company's press release.
  volterapower.com/post/voltera-opens-12-charging-hubs-for-electric-ride-hail-robotaxi-fleets-in-2026
