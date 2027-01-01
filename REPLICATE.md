# How to replicate the results of the paper

*Coupled Power-Transportation Resilience Under Multiple Hazards: Siting and Sharing Autonomous Vehicle Charging Depots in Los Angeles*

Every random draw comes from a seed, so you should get the same numbers, not just similar ones. You can stop after step 3: it
rebuilds every table and figure from the run files that are already in this repo, in about a minute. Steps 4 and 5 rerun the simulation itself.

| Step | What you do | Time |
|---|---|---|
| 1 | Get the code | 1 min |
| 2 | Install the packages | 5 min |
| 3 | Rebuild the tables and figures from the saved runs | 1 min |
| 4 | Check that the simulation gives the same numbers on your computer | 5 min with PyPy, 7 min without |
| 5 | Rerun everything from zero | about 1 h 15 min with PyPy on 2 cores; allow 2-3 times that without |
| 6 | Optional: redo the calibration | 5 min with PyPy |

## Step 1. Get the code

```bash
git clone https://github.com/AlisaZhang110/CAV-Resilience-Power-Grid.git
cd CAV-Resilience-Power-Grid
```

Until pull request #5 is merged, this work is on a branch, so also run:

```bash
git checkout fleet-scale-and-deck-settings
```

Run every command below from this folder.

## Step 2. Install the packages

You need Python 3.10 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-paper.txt  # the exact versions used for the paper (Python 3.13)
export PYTHONPATH=.                    # Windows PowerShell: $env:PYTHONPATH="."
```

If a version is not available for your Python, use `pip install -r requirements.txt` instead.

**Optional, useful for step 5: PyPy.** It is another Python that runs long simulations 2-3 times faster; the results are the same. Download it from
<https://pypy.org>, then:

```bash
/path/to/pypy3 -m ensurepip
/path/to/pypy3 -m pip install "networkx>=3,<3.3"
export CAV_SIM_PYTHON=/path/to/pypy3
```

The paper's runs used PyPy 7.3.15 (Python 3.9) with networkx 3.2.1 on Linux. Without `CAV_SIM_PYTHON`, your normal Python is used.

## Step 3. Rebuild the tables and figures

```bash
python -m coupled.paper_results    # all tables and the numbers in the text
python -m coupled.paper_figures    # Figures 1 to 4
```

Then open `coupled/results/paper_results.md` and compare it with the paper:

| In the paper | Where to look |
|---|---|
| Table 1 (parameters) | `coupled/results/parameters.csv`, the long version (written by `python -m coupled.parameter_table`) |
| Table 2 (failure modes) | `data/Failure_Mode_Table.xlsx` and `coupled/scenarios.py`; rates also in `parameters.csv` |
| Section 3.1, traffic incidents | `paper_results.md`, "Section 3.1" |
| Table 3 and Figure 3 (event days, recovery) | "Table 3"; `coupled/figures/paper_fig3_recovery.png` |
| Table 4 (harm by cause) | "Table 4" |
| Table 5 (60 storms, other assumptions) | "Table 5" |
| Figure 4 and Section 3.2 (fifth depot) | "Figure 4"; `coupled/figures/paper_fig4_sites.png` |
| Table 6 and Section 3.3 (sharing) | "Table 6" |
| Section 4, limits | "Section 4" |
| Figures 1 and 2 (map, model steps) | `coupled/figures/paper_fig1_map.png`, `paper_fig2_model.png` |

**What should match.** The estimates match exactly. The 95% intervals come from random resampling, so they can differ slightly from the paper.
The figures show the same data, but letters can look slightly different, because the fonts on your computer may differ.

## Step 4. Check the simulation on your computer

```bash
python -m coupled.paper_checks verify
```

This reruns one seed of every group in every run file and compares it with the saved file. It should end with
`All files reproduced.` We tested this in a fresh copy, with normal Python and with PyPy: every value was the same. If a line says `DIFFERENT`, check the package versions first.

## Step 5. Rerun everything

These commands overwrite the files in `coupled/results/`. `git status` then shows whether anything changed.

```bash
# the three scenarios
python -m coupled.paper_scenarios sites        # scenarios 1 and 2: 11 hazards, four depots plus each of six sites   (17 min)
python -m coupled.paper_scenarios paths        # scenario 1: dark signals, stopped AVs, depot power on and off        (6 min)
python -m coupled.paper_scenarios fleets       # scenario 3: fleets A, B, C and the sharing rules                    (11 min)

# recovery, traffic incidents and robustness tests
python -m coupled.paper_checks all             # (40 min)

# then step 3 again
python -m coupled.paper_results
python -m coupled.paper_figures
```

Times are with PyPy on 2 cores. To run only one of the checks, give its name instead of `all`:

| Name | Used for | Simulated days |
|---|---|---|
| `recovery` | Figure 3, Table 3 (72-hour columns) | 210 runs of 4 days |
| `incidents` | Section 3.1, traffic incidents | 1,400 |
| `storms` | Table 5 | 1,080 |
| `sharing` | Section 3.3: fixed demand; a seventh depot instead of sharing | 280 |
| `demand` | Section 3.2: more trips to Downtown and LAX | 280 |
| `cap` | Section 4: cap on travel time | 120 |
| `bigdepot` | Section 4: larger depots on the feeder | 160 |
| `fine` | Section 3.3: 1 model AV = 5 real ones | 80 |

## Step 6. Optional: redo the calibration

One number in the model is fitted to the San Francisco outage of December 20, 2025: the time a remote agent spends on a request.

```bash
python -m coupled.paper_scenarios calibrate 4.1
```

This replays the outage 600 times. With 4.1 minutes per request, service stops at 17.76 h (about 5:46 pm) in the median replay
(`suspended_at_h`); in San Francisco it stopped at about 5:55 pm. The model gives 0.75 long stops per AV, against 1.9 reported for all causes. Add
other values, such as `3.9 4.1 4.5`, to compare them (3.9 gives 18.32 h). Use many replays: with 150 the median moves by up to half an hour.

It is already set in `coupled/config.py` (`RA_HANDLE_MIN_FINE`). Repair times of the power lines are fitted in the same way by
`python -m coupled.calibrate_outages`.

## To change an assumption

Every assumption is in `coupled/config.py` (and the hazards in `coupled/scenarios.py`), with its source or `[ASSUMPTION]` next to it.
Change the value, rerun step 5, and compare.

## Things to know

- One model AV stands for ten real ones, and one model car for about 50-150, so use the results to compare hazards, sites and sharing
  rules, not to forecast waiting times.
- "Storm" means failing power lines only. Rain is a separate event.
- The percentages for storms depend on one assumption: the operator suspends service when waits for remote help stay long
  (last row of Table 5).
