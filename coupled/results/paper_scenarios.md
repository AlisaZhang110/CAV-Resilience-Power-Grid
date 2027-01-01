# The three scenarios of the paper

From `python -m coupled.paper_scenarios report`. 1 model AV = 10 real AVs. ± = 95% interval.

## 1. Resilience under multiple hazards (fleet A, four existing depots)

| Day | On time, % | Change, points | Drivers' delay, min/trip | Hours suspended |
|---|---|---|---|---|
| ordinary | 98.5 | +0.0 ± 0.0 | 4.5 | 0.0 |
| rain | 97.7 | -0.9 ± 0.5 | 7.0 | 0.0 |
| line_fault | 97.9 | -0.8 ± 1.4 | 4.6 | 0.2 |
| planned | 98.7 | +0.0 ± 0.1 | 4.5 | 0.0 |
| med | 72.0 | -26.7 ± 14.6 | 7.1 | 5.2 |
| psps | 92.9 | -5.7 ± 5.6 | 4.7 | 1.3 |
| fire1 | 97.4 | -1.2 ± 0.6 | 7.5 | 0.0 |
| fire3 | 57.7 | -41.0 ± 9.7 | 14.3 | 6.4 |
| flood100 | 98.3 | -0.4 ± 0.2 | 4.9 | 0.0 |
| flood500 | 37.6 | -61.1 ± 5.8 | 6.1 | 10.4 |
| quake | 58.3 | -40.4 ± 11.9 | 33.4 | 7.7 |
| stall | 52.1 | -46.6 ± 10.7 | 4.3 | 9.9 |

| Event | Service lost in 72 h, hours | Lowest 3-h level, % | Back at 90% after, h |
|---|---|---|---|
| line_fault | 0.6 (-0.1–1.7) | 92 | 0 |
| med | 10.6 (5.9–15.5) | 43 | 36 |
| psps | 3.3 (1.4–5.5) | 80 | 38 |
| fire3 | 22.6 (19.1–26.1) | 46 | 69 |
| quake | 41.0 (37.2–45.1) | 2 | > 72 |
| stall | 12.8 (11.5–14.4) | 0 | 17 |

| Event | Measure | No grid outage | Full model | C depot power | A slower roads | B stopped AVs |
|---|---|---|---|---|---|---|
| med | on time, points | 98.68 | 71.98 | -1.58 | +0.33 | -25.45 |
| med | drivers' delay, min/trip | 4.51 | 7.14 | -0.08 | +1.87 | +0.84 |
| psps | on time, points | 98.68 | 92.94 | -0.76 | +0.99 | -5.98 |
| psps | drivers' delay, min/trip | 4.51 | 4.68 | +0.00 | +0.14 | +0.02 |
| fire3 | on time, points | 86.65 | 57.67 | +0.23 | -0.50 | -28.71 |
| fire3 | drivers' delay, min/trip | 11.66 | 14.26 | -0.05 | +2.16 | +0.50 |
| quake | on time, points | 82.04 | 58.28 | -3.86 | -3.36 | -16.53 |
| quake | drivers' delay, min/trip | 21.26 | 33.44 | -0.04 | +6.44 | +5.78 |

## 2. Where to add a depot (fleet A)

| Fifth depot | On time over a year, % | Change, points | Mean wait, min | Change, min | Drivers' delay, change in min/trip |
|---|---|---|---|---|---|
| Downtown | 99.15 | +0.76 ± 0.36 | 1.52 | -0.51 ± 0.16 | -0.029 ± 0.008 |
| Hollywood | 99.15 | +0.76 ± 0.36 | 1.55 | -0.48 ± 0.15 | -0.028 ± 0.007 |
| Mid-City | 98.89 | +0.51 ± 0.35 | 1.80 | -0.23 ± 0.17 | -0.028 ± 0.006 |
| Pasadena | 98.84 | +0.45 ± 0.43 | 1.80 | -0.23 ± 0.21 | -0.021 ± 0.008 |
| West Hollywood | 98.64 | +0.25 ± 0.23 | 1.81 | -0.21 ± 0.12 | -0.009 ± 0.005 |
| Playa del Rey | 98.40 | +0.01 ± 0.13 | 2.00 | -0.03 ± 0.05 | -0.002 ± 0.005 |
| (none) | 98.39 | +0.00 ± 0.00 | 2.03 | +0.00 ± 0.00 | +0.000 ± 0.000 |

## 3. Depot sharing as fleets B and C enter

Six depots in every row; + is better for on time.

| Chargers | Fleets | Rule | All: on time, % | A: on time, % | B: on time, % | C: on time, % | All: vs own, points | A: vs own, points | B: vs own, points | C: vs own, points |
|---|---|---|---|---|---|---|---|---|---|---|
| 30 per depot, yearly | A+B | own | 97.50 | 98.20 | 96.25 | – | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | – |
| 30 per depot, yearly | A+B | all | 98.92 | 99.12 | 98.55 | – | +1.41 ± 0.31 | +0.92 ± 0.45 | +2.30 ± 0.58 | – |
| 30 per depot, yearly | A+B+C | own | 96.26 | 98.28 | 95.51 | 67.47 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 | +0.00 ± 0.00 |
| 30 per depot, yearly | A+B+C | newcomers | 96.61 | 98.32 | 96.36 | 68.27 | +0.35 ± 0.17 | +0.04 ± 0.11 | +0.84 ± 0.42 | +0.80 ± 1.14 |
| 30 per depot, yearly | A+B+C | all | 97.91 | 99.13 | 98.56 | 69.52 | +1.65 ± 0.31 | +0.85 ± 0.38 | +3.05 ± 0.77 | +2.05 ± 1.46 |
| 20 per depot: ordinary / storm / PSPS / earthquake | A+B | own | 97.7 / 71.4 / 94.0 / 57.4 | 98.5 / 71.1 / 96.7 / 58.5 | 96.2 / 72.0 / 89.3 / 55.5 | – | +0.0 / +0.0 / +0.0 / +0.0 | +0.0 / +0.0 / +0.0 / +0.0 | +0.0 / +0.0 / +0.0 / +0.0 | – |
| 20 per depot: ordinary / storm / PSPS / earthquake | A+B | all | 99.2 / 73.2 / 95.9 / 58.7 | 99.5 / 72.8 / 97.1 / 58.9 | 98.7 / 73.9 / 93.8 / 58.2 | – | +1.5 / +1.8 / +1.9 / +1.2 | +1.0 / +1.8 / +0.4 / +0.4 | +2.5 / +1.9 / +4.4 / +2.7 | – |
| 20 per depot: ordinary / storm / PSPS / earthquake | A+B+C | own | 93.6 / 67.7 / 88.5 / 55.1 | 98.5 / 71.8 / 95.3 / 57.9 | 87.6 / 62.8 / 81.4 / 51.9 | 67.0 / 45.0 / 40.4 / 37.9 | +0.0 / +0.0 / +0.0 / +0.0 | +0.0 / +0.0 / +0.0 / +0.0 | +0.0 / +0.0 / +0.0 / +0.0 | +0.0 / +0.0 / +0.0 / +0.0 |
| 20 per depot: ordinary / storm / PSPS / earthquake | A+B+C | newcomers | 96.7 / 70.3 / 91.9 / 56.7 | 98.6 / 72.9 / 97.5 / 58.3 | 96.1 / 68.4 / 86.9 / 55.6 | 67.4 / 44.3 / 39.1 / 37.5 | +3.1 / +2.7 / +3.4 / +1.6 | +0.1 / +1.1 / +2.2 / +0.4 | +8.5 / +5.6 / +5.5 / +3.8 | +0.3 / -0.7 / -1.3 / -0.4 |
| 20 per depot: ordinary / storm / PSPS / earthquake | A+B+C | all | 98.3 / 70.2 / 94.4 / 58.4 | 99.6 / 72.3 / 97.4 / 60.2 | 98.8 / 69.0 / 94.3 / 57.0 | 69.8 / 43.9 / 40.7 / 39.0 | +4.7 / +2.5 / +5.9 / +3.3 | +1.1 / +0.5 / +2.1 / +2.3 | +11.2 / +6.2 / +12.9 / +5.1 | +2.8 / -1.1 / +0.3 / +1.1 |
