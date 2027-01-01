# Coupled simulation results

On time = picked up within 20 minutes of the request. Waits are capped at 20 minutes, and a request that is never picked up counts as 20.

## Scenario rates used for annual weighting

| Scenario | Rows | Events / yr | Days per event | Basis |
|---|---|---|---|---|
| Rain day | 1b | 34.1 | 1 | [DOC] NOAA normals, 34.1 rain days/yr |
| Line fault (unplanned) | 9 | 8.565 | 1 | each utility's SAIFI -> faults/line-yr LADWP 0.091, SCE 0.124, PWP 0.053; x 32 lines |
| Planned outage | 11 | 6.747 | 1 | [DOC] SCE planned SAIFI 0.311 -> 0.070/line-yr x 32 lines x 3 feeders |
| Major event day (storm) | 10 | 0.3743 | 1 | [DOC] 0.1834/customer-yr / 0.49 mean share interrupted |
| PSPS (WUI zone) | 12 | 0.5 | 1.5 | [DOC] 5 LA County events/yr x q = 0.10 [ASSUMPTION; q is a GAP] |
| Wildfire, 1 edge closed | 13 | 0.1108 | 10 | [DOC] column H; median closure 1-2 weeks -> 10 days |
| Wildfire, 3 edges + PSPS | 14 (+12) | 0.01598 | 1.5 | [DOC] column H; common-cause wind event; Hollywood dark too |
| Flood, 100-yr edge | 15 | 0.008 | 1 | [DOC] 0.8%/yr per SFHA edge x 1 edge |
| Flood, 500-yr regional | 16 | 0.002 | 2 | [DOC] 0.2%/yr regional AEP |
| Earthquake M>=6.7 | 18 | 0.02291 | 1 | [DOC] UCERF3 0.0305/yr x P(>=3 edges | event) = 0.75 [ASSUMPTION, table range 0.5-1.0] |
| AV fleet stall (Waymo) | 7 | 0.0831 | 1 | [DOC] column H (scenario row, ~1/yr city-wide x area factor) |

## 5th depot, whole year (one operator, 15 AVs, existing depots 1, 2, 4, 5)

| 5th depot | On time, % | Change, points | SE | Wait, min | Change, min | SE  |
|---|---|---|---|---|---|---|
| Hollywood | 90.31 | +1.39 | 0.16 | 6.44 | -0.27 | 0.04 |
| Downtown LA | 90.19 | +1.28 | 0.17 | 6.41 | -0.30 | 0.04 |
| Pasadena | 89.55 | +0.63 | 0.19 | 6.67 | -0.04 | 0.05 |
| Mid-City | 89.41 | +0.49 | 0.17 | 6.59 | -0.11 | 0.04 |
| West Hollywood | 89.17 | +0.25 | 0.17 | 6.64 | -0.07 | 0.04 |
| (none) | 88.92 | +0.00 | 0.00 | 6.71 | +0.00 | 0.00 |
| Playa del Rey | 88.90 | -0.02 | 0.10 | 6.68 | -0.02 | 0.02 |

Downtown minus Hollywood: -0.11 ± 0.26 points on time, -0.03 ± 0.07 min of wait (95%).

## A day of each kind, existing 4 depots

| Day | On time, % | Never picked up, % | Wait, min | Drivers' delay, min/trip | Dark node-hours | AV stops of 2+ min | Hours suspended |
|---|---|---|---|---|---|---|---|
| Ordinary weekday | 89.4 | 0.1 | 6.6 | 4.9 | 0.0 | 0.0 | 0.0 |
| Rain day (1b) | 85.7 | 0.3 | 7.2 | 7.6 | 0.0 | 0.0 | 0.0 |
| Line fault (9) | 88.7 | 1.3 | 6.7 | 4.9 | 1.9 | 0.9 | 0.3 |
| Planned outage (11) | 88.3 | 1.8 | 6.8 | 5.0 | 1.4 | 0.8 | 0.3 |
| Major event day (10) | 68.1 | 23.5 | 9.7 | 6.3 | 26.4 | 7.3 | 4.6 |
| PSPS (12) | 82.0 | 8.6 | 7.7 | 5.0 | 32.4 | 2.0 | 1.9 |
| Wildfire, 1 edge (13) | 85.2 | 0.3 | 7.1 | 7.8 | 0.0 | 0.0 | 0.0 |
| Wildfire, 3 edges + PSPS (14) | 48.3 | 42.8 | 12.4 | 12.3 | 72.0 | 6.9 | 6.7 |
| Flood, 100-yr (15) | 88.3 | 0.1 | 6.8 | 5.2 | 12.2 | 0.0 | 0.0 |
| Flood, 500-yr (16) | 39.2 | 56.0 | 13.8 | 6.2 | 48.0 | 8.5 | 9.1 |
| Earthquake (18) | 45.7 | 47.0 | 13.0 | 37.5 | 97.0 | 33.3 | 9.1 |
| AV fleet stall (7) | 49.4 | 45.2 | 12.5 | 4.6 | 0.0 | 0.0 | 9.6 |


## Traffic: % change in congestion delay from baseline (definition: `traffic_metric.py`)

Baseline = ordinary weekday, existing 4 depots. The 5th-depot effect and its hours are for the model's AV share (~5.7% of vehicle miles); a 900-AV fleet is well below that.

| Hazard day, existing 4 depots | % change | 95% low | 95% high | Trips that can't finish, % |
|---|---|---|---|---|
| Earthquake (18) | +677.6 | +575.0 | +777.9 | 2.4 |
| Wildfire, 3 edges + PSPS (14) | +167.8 | +138.4 | +196.9 | 10.6 |
| Wildfire, 1 edge (13) | +61.6 | +50.3 | +74.2 | 0.0 |
| Rain day (1b) | +56.7 | +52.4 | +61.2 | 0.0 |
| Major event day (10) | +30.7 | +21.7 | +41.1 | 0.0 |
| Flood, 500-yr (16) | +26.7 | +24.9 | +28.5 | 20.0 |
| Flood, 100-yr (15) | +8.7 | +7.7 | +9.7 | 0.0 |
| PSPS (12) | +3.2 | +2.7 | +3.8 | 0.0 |
| Planned outage (11) | +2.8 | +0.3 | +6.2 | 0.0 |
| Line fault (9) | +1.6 | +0.5 | +3.3 | 0.0 |
| AV fleet stall (7) | -5.3 | -6.1 | -4.5 | 0.0 |

| 5th depot | Yearly traffic, % of baseline | 95% low | 95% high | Thousand person-hours / yr |
|---|---|---|---|---|
| Downtown LA | -0.68 | -0.82 | -0.55 | -1,520 |
| Hollywood | -0.63 | -0.76 | -0.49 | -1,394 |
| Mid-City | -0.63 | -0.76 | -0.49 | -1,390 |
| Pasadena | -0.62 | -0.76 | -0.47 | -1,371 |
| West Hollywood | -0.19 | -0.32 | -0.05 | -424 |
| Playa del Rey | -0.04 | -0.13 | +0.06 | -80 |


## Delay added by dark signals, % (range of the arterial capacity factor)

| Day | factor 0.4 (model) | 0.3 | 0.2 |
|---|---|---|---|
| Line fault (9) | +2 | +2 | +2 |
| Planned outage (11) | +3 | +3 | +4 |
| Major event day (10) | +31 | +40 | +50 |
| PSPS (12) | +3 | +5 | +7 |
| Wildfire, 3 edges + PSPS (14) | +13 | +18 | +23 |
| Flood, 100-yr (15) | +2 | +2 | +3 |
| Flood, 500-yr (16) | +88 | +119 | +161 |
| Earthquake (18) | +45 | +50 | +55 |


## Resilience: service lost in the 72 h after an event

| Event | Depots | Service lost, h | 95% low | 95% high | Lowest point, % | Back at 90% after, h |
|---|---|---|---|---|---|---|
| Line fault (9) | +Downtown LA | 0.7 | 0.3 | 1.3 | 94 | 0 |
| Line fault (9) | +Hollywood | 0.7 | 0.2 | 1.4 | 95 | 0 |
| Line fault (9) | existing 4 | 0.5 | 0.0 | 1.2 | 95 | 0 |
| Major event day (10) | +Downtown LA | 9.5 | 7.1 | 12.1 | 53 | 31 |
| Major event day (10) | +Hollywood | 10.1 | 7.7 | 12.8 | 53 | 34 |
| Major event day (10) | existing 4 | 9.0 | 6.9 | 11.2 | 53 | 27 |
| PSPS (12) | +Downtown LA | 9.5 | 7.8 | 11.1 | 64 | 46 |
| PSPS (12) | +Hollywood | 9.9 | 8.5 | 11.5 | 60 | 45 |
| PSPS (12) | existing 4 | 10.0 | 8.3 | 11.9 | 65 | 48 |
| Wildfire, 3 edges + PSPS (14) | +Downtown LA | 27.3 | 25.2 | 29.2 | 38 | > 72 |
| Wildfire, 3 edges + PSPS (14) | +Hollywood | 27.5 | 25.3 | 29.6 | 38 | > 72 |
| Wildfire, 3 edges + PSPS (14) | existing 4 | 27.1 | 24.8 | 29.3 | 38 | > 72 |
| Earthquake (18) | +Downtown LA | 47.0 | 45.5 | 48.6 | 2 | > 72 |
| Earthquake (18) | +Hollywood | 46.5 | 44.9 | 48.0 | 1 | > 72 |
| Earthquake (18) | existing 4 | 46.8 | 45.3 | 48.2 | 1 | > 72 |
| AV fleet stall (7) | +Downtown LA | 13.2 | 12.3 | 14.1 | 0 | 19 |
| AV fleet stall (7) | +Hollywood | 13.3 | 12.3 | 14.2 | 0 | 19 |
| AV fleet stall (7) | existing 4 | 13.0 | 12.0 | 13.9 | 0 | 18 |


## Which grid route does the harm? (Shapley shares, existing 4 depots)

| Day | Measure | Without grid outage | Full model | Depot power | Slower roads at dark signals | AVs stopped at dark signals |
|---|---|---|---|---|---|---|
| Major event day (10) | riders on time, points | 89.75 | 68.12 | +0.02 | -1.56 | -20.09 |
| Major event day (10) | drivers' delay, min/trip | 4.82 | 6.30 | -0.01 | +1.49 | -0.00 |
| PSPS (12) | riders on time, points | 89.75 | 82.01 | -0.05 | +0.41 | -8.10 |
| PSPS (12) | drivers' delay, min/trip | 4.82 | 4.98 | -0.00 | +0.17 | -0.01 |
| Wildfire, 3 edges + PSPS (14) | riders on time, points | 70.63 | 48.27 | -0.08 | +0.93 | -23.22 |
| Wildfire, 3 edges + PSPS (14) | drivers' delay, min/trip | 10.85 | 12.31 | +0.01 | +1.76 | -0.31 |
| Earthquake (18) | riders on time, points | 62.07 | 45.74 | -2.54 | -2.80 | -10.98 |
| Earthquake (18) | drivers' delay, min/trip | 26.43 | 37.49 | -0.35 | +10.42 | +0.99 |


## Remote assistance: riders on time (%) if agents need more or less time per request (existing 4 depots)

| Day | AVs never ask | half the time | model | double |
|---|---|---|---|---|
| Wildfire, 3 edges + PSPS (14) | 67.7 | 65.0 | 50.0 | 27.7 |
| Major event day (10) | 85.6 | 74.5 | 66.4 | 57.1 |
| PSPS (12) | 89.5 | 89.5 | 82.4 | 54.1 |
| Earthquake (18) | 57.0 | 49.7 | 48.8 | 47.9 |


## Does the feeder mapping matter? Yearly change in riders on time (points) by 5th depot

| Node -> bus table | West Hollywood | Downtown LA | Playa del Rey | Mid-City | Hollywood | Pasadena |
|---|---|---|---|---|---|---|
| model | +0.25 | +1.28 | -0.02 | +0.49 | +1.39 | +0.63 |
| random 1 | +0.30 | +1.31 | -0.01 | +0.55 | +1.43 | +0.66 |
| random 2 | +0.31 | +1.30 | -0.01 | +0.48 | +1.41 | +0.66 |
| random 3 | +0.29 | +1.31 | -0.02 | +0.55 | +1.43 | +0.66 |
| random 4 | +0.30 | +1.30 | -0.01 | +0.56 | +1.43 | +0.66 |
| random 5 | +0.30 | +1.29 | -0.03 | +0.46 | +1.45 | +0.66 |
| random 6 | +0.30 | +1.31 | -0.01 | +0.50 | +1.43 | +0.66 |


## Two operators, whole year: riders on time, %

| Operator 2 AVs | Layout | All | Operator 1 | Operator 2 | Mean wait, min |
|---|---|---|---|---|---|
| 5 | T5:universal+6 | 84.21 | 89.58 | 68.21 | 7.89 |
| 5 | T5:universal+9 | 84.11 | 89.76 | 67.30 | 7.90 |
| 5 | T5:universal+10 | 84.06 | 89.45 | 67.98 | 8.02 |
| 5 | T5:universal+8 | 83.71 | 89.31 | 66.81 | 8.04 |
| 5 | T5:universal+3 | 83.53 | 89.10 | 66.91 | 8.04 |
| 5 | T5:exclusive+6 | 83.43 | 88.89 | 67.22 | 8.13 |
| 5 | T5:shared_existing | 83.37 | 88.89 | 67.06 | 8.13 |
| 5 | T5:exclusive+9 | 83.26 | 88.83 | 66.79 | 8.12 |
| 5 | T5:exclusive+8 | 82.99 | 88.87 | 65.53 | 8.13 |
| 5 | T5:universal+7 | 82.93 | 88.28 | 67.12 | 8.20 |
| 5 | T5:exclusive+7 | 82.66 | 88.72 | 64.74 | 8.24 |
| 5 | T5:exclusive+10 | 82.25 | 89.05 | 61.93 | 8.26 |
| 5 | T5:exclusive+3 | 82.13 | 88.57 | 62.92 | 8.29 |
| 10 | T10:universal+9 | 86.93 | 89.23 | 83.56 | 7.38 |
| 10 | T10:universal+6 | 86.69 | 89.29 | 82.91 | 7.35 |
| 10 | T10:universal+8 | 86.47 | 88.91 | 82.90 | 7.38 |
| 10 | T10:universal+10 | 86.09 | 89.01 | 81.82 | 7.58 |
| 10 | T10:universal+3 | 86.07 | 88.88 | 81.92 | 7.50 |
| 10 | T10:shared_existing | 86.03 | 88.15 | 82.89 | 7.60 |
| 10 | T10:exclusive+9 | 85.66 | 88.88 | 81.02 | 7.66 |
| 10 | T10:universal+7 | 85.62 | 88.00 | 82.05 | 7.59 |
| 10 | T10:exclusive+8 | 85.33 | 88.79 | 80.26 | 7.72 |
| 10 | T10:exclusive+6 | 85.09 | 88.52 | 80.13 | 7.74 |
| 10 | T10:exclusive+7 | 84.94 | 88.83 | 79.18 | 7.82 |
| 10 | T10:exclusive+3 | 84.02 | 88.60 | 77.31 | 7.93 |
| 10 | T10:exclusive+10 | 83.00 | 89.02 | 74.11 | 8.18 |
| 15 | T15:universal+9 | 89.61 | 89.62 | 89.61 | 6.53 |
| 15 | T15:universal+6 | 89.57 | 89.49 | 89.62 | 6.48 |
| 15 | T15:universal+8 | 88.98 | 89.01 | 88.92 | 6.55 |
| 15 | T15:universal+10 | 88.83 | 89.45 | 88.16 | 6.70 |
| 15 | T15:universal+3 | 88.48 | 87.94 | 89.01 | 6.70 |
| 15 | T15:shared_existing | 88.48 | 87.92 | 89.08 | 6.77 |
| 15 | T15:universal+7 | 88.26 | 87.82 | 88.73 | 6.73 |
| 15 | T15:exclusive+6 | 87.49 | 88.52 | 86.43 | 7.04 |
| 15 | T15:exclusive+9 | 87.32 | 87.68 | 86.95 | 7.09 |
| 15 | T15:exclusive+7 | 87.17 | 88.27 | 86.06 | 7.21 |
| 15 | T15:exclusive+8 | 86.88 | 88.15 | 85.58 | 7.22 |
| 15 | T15:exclusive+3 | 85.94 | 87.87 | 83.99 | 7.32 |
| 15 | T15:exclusive+10 | 84.49 | 87.57 | 81.34 | 7.77 |

