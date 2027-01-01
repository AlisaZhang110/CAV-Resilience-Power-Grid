# Results of the paper

Written by `python -m coupled.paper_results` from the run files in this folder. See REPLICATE.md.

Delay on the ordinary weekday: 4.48 min per trip, so one point is 2.7 s per trip.

## Section 3.1: traffic incidents

| Switched off | Share of weekday delay, % |
|---|---|
| All incidents | 18.2 (16.0 to 20.5) |
| Blocked lanes and shoulders | 7.6 (7.2 to 8.0) |
| Major incidents | 7.0 (4.7 to 9.5) |
| Closed freeway links | 3.7 (2.7 to 4.8) |
| Incidents that involve AVs | 0.1 (0.1 to 0.2) |

## Table 3: scenario 1, change from an ordinary weekday

| Hazard | Extra congestion that day, % | Over a year, points | Trips that cannot finish, % | Extra congestion over 72 h, % | Gone after, h | Riders on time, % |
|---|---|---|---|---|---|---|
| Rain | 55.9 (46.5 to 65.6) | 5.22 | 0.0 | - | - | 97.7 |
| Wildfire, one road | 66.8 (38.7 to 100.3) | 0.20 | 0.0 | - | - | 97.4 |
| Line fault | 1.7 (0.4 to 3.7) | 0.04 | 0.0 | 0.9 (0.1 to 2.2) | 4 (0-5) | 97.9 |
| Planned outage | 0.3 (0.0 to 0.8) | 0.01 | 0.0 | - | - | 98.7 |
| Storm | 58.2 (20.0 to 104.9) | 0.06 | 0.0 | 25.3 (12.4 to 39.7) | 37 (13-50) | 72.0 |
| PSPS | 3.6 (2.9 to 4.5) | 0.01 | 0.0 | 3.0 (2.1 to 4.0) | 28 (0-36) | 92.9 |
| Wildfire, three roads | 232.2 (151.4 to 319.2) | 0.02 | 9.0 | 200.3 (142.0 to 256.3) | > 72 | 57.7 |
| Flood, 100-year | 7.7 (5.9 to 9.7) | 0.00 | 0.0 | - | - | 98.3 |
| Flood, 500-year | 31.0 (24.6 to 38.9) | 0.00 | 20.0 | - | - | 37.6 |
| Earthquake, M >= 6.7 | 623.4 (389.1 to 892.4) | 0.04 | 4.1 | 905.3 (751.8 to 1064.1) | > 72 | 58.3 |
| Loss of connectivity | -4.9 (-6.2 to -3.6) | 0.00 | 0.0 | -1.7 (-2.2 to -1.2) | 0 (0-0) | 52.1 |

Figure 3 (recovery): Wildfire, three roads peaks at 509% in hour 17, third day 182%; Line fault peaks at 17% in hour 0, third day 0%; Storm peaks at 142% in hour 8, third day 0%; PSPS peaks at 19% in hour 26, third day 0%; Earthquake, M >= 6.7 peaks at 1,524% in hour 2, third day 731%; Loss of connectivity peaks at 1% in hour 0, third day 0%.

Wildfire, three roads, if each unfinished trip counted as an hour of delay: 363%.
Flood, 500-year, if each unfinished trip counted as an hour of delay: 352%.
Earthquake, M >= 6.7, if the third day's extra delay lasted 30 days: 1.4 points a year.
Wildfire, three roads, if the third day's extra delay lasted 30 days: 0.2 points a year.

## Table 4: harm on the day, by cause

The paper prints the storm and the earthquake; the other two are quoted in the text.

| Event | Measure | Closed roads | A: dark signals | B: stopped AVs | C: depot power | Total |
|---|---|---|---|---|---|---|
| Storm | Delay, % | 0.0 (0.0 to 0.0) | 41.4 (15.5 to 71.0) | 18.6 (3.7 to 38.6) | -1.8 (-5.5 to 1.2) | 58.2 (19.7 to 103.8) |
| Storm | Riders on time, points | 0.0 (0.0 to 0.0) | 0.3 (-0.9 to 1.9) | -25.4 (-38.9 to -12.3) | -1.6 (-3.6 to 0.0) | -26.7 (-41.4 to -12.4) |
| PSPS | Delay, % | 0.0 (0.0 to 0.0) | 3.2 (2.6 to 3.9) | 0.3 (0.0 to 0.8) | 0.1 (0.0 to 0.2) | 3.6 (2.9 to 4.6) |
| PSPS | Riders on time, points | 0.0 (0.0 to 0.0) | 1.0 (-0.5 to 2.8) | -6.0 (-11.7 to -1.7) | -0.8 (-1.9 to 0.1) | -5.7 (-11.7 to -1.2) |
| Wildfire, three roads | Delay, % | 158.3 (94.6 to 224.5) | 47.8 (33.2 to 64.0) | 11.1 (4.0 to 20.1) | -1.1 (-4.0 to 1.5) | 216.1 (135.8 to 301.3) |
| Wildfire, three roads | Riders on time, points | -12.0 (-14.9 to -9.2) | -0.5 (-2.3 to 1.4) | -28.7 (-39.9 to -17.7) | 0.2 (-1.3 to 1.7) | -41.0 (-50.4 to -31.6) |
| Earthquake, M >= 6.7 | Delay, % | 371.1 (214.8 to 572.6) | 142.7 (84.6 to 214.0) | 128.0 (71.9 to 193.1) | -0.9 (-15.6 to 15.8) | 640.9 (399.1 to 912.3) |
| Earthquake, M >= 6.7 | Riders on time, points | -16.6 (-25.1 to -9.7) | -3.4 (-5.3 to -1.7) | -16.5 (-21.7 to -11.9) | -3.9 (-6.2 to -1.6) | -40.4 (-52.0 to -29.3) |

## Table 5: the same 60 storms under other assumptions

| Assumption | Delay, % | Difference | A | B | A minus B (not in the paper) | On time, points | Difference |
|---|---|---|---|---|---|---|---|
| Main model (23%, 4.1 min) | 46 | - | 34 | 13 | 21 (13 to 30) | -23.2 | - |
| Help rate 11.5%, 8.2 min | 45 | -1 (-5 to 5) | 37 | 8 | 30 (19 to 42) | -25.2 | -2 (-6 to 1) |
| Help rate 46%, 2.05 min | 60 | 14 (5 to 25) | 39 | 20 | 19 (10 to 30) | -24.1 | -1 (-4 to 2) |
| Help rate 11.5%, 4.1 min | 39 | -7 (-12 to -2) | 36 | 3 | 33 (21 to 47) | -13.2 | 10 (5 to 16) |
| Help rate 46%, 4.1 min | 73 | 27 (13 to 44) | 40 | 33 | 8 (-3 to 20) | -33.1 | -10 (-15 to -5) |
| No signal has a battery | 90 | 44 (25 to 65) | - | - | - | -30.9 | -8 (-12 to -4) |
| Every signal has a battery | 37 | -9 (-18 to -2) | - | - | - | -12.6 | 11 (6 to 16) |
| Agent time halved | 41 | -5 (-10 to 0) | - | - | - | -12.3 | 11 (6 to 16) |
| Agent time doubled | 55 | 9 (3 to 17) | - | - | - | -34.6 | -11 (-17 to -6) |
| Service never suspended | 118 | 72 (42 to 106) | 38 | 80 | -42 (-65 to -23) | -13.1 | 10 (6 to 15) |

## Figure 4: scenario 2, a fifth depot

| Fifth depot | Yearly congestion, points | Riders on time, points |
|---|---|---|
| Downtown | -0.65 (-0.81 to -0.45) | +0.76 ± 0.36 |
| Hollywood | -0.63 (-0.76 to -0.48) | +0.76 ± 0.36 |
| Mid-City | -0.63 (-0.75 to -0.50) | +0.51 ± 0.35 |
| Pasadena | -0.46 (-0.63 to -0.26) | +0.45 ± 0.43 |
| West Hollywood | -0.19 (-0.31 to -0.08) | +0.25 ± 0.23 |
| Playa del Rey | -0.05 (-0.16 to 0.07) | +0.01 ± 0.13 |

Mid-City minus Pasadena: -0.17 (-0.33 to -0.03) points.
Mid-City minus West Hollywood: -0.43 (-0.54 to -0.33) points.
Riders on time, Downtown minus Mid-City: +0.26 ± 0.14 points.
Riders on time, Hollywood minus Mid-City: +0.25 ± 0.16 points.

Ordinary days if Downtown and LAX draw three times as many trips:

| Fifth depot | Congestion, % |
|---|---|
| Downtown | -0.36 (-0.49 to -0.23) |
| Hollywood | -0.34 (-0.51 to -0.15) |
| Mid-City | -0.37 (-0.56 to -0.19) |
| Pasadena | -0.38 (-0.53 to -0.23) |
| West Hollywood | -0.07 (-0.25 to 0.12) |
| Playa del Rey | 0.07 (-0.08 to 0.21) |

## Table 6: scenario 3, depot sharing

Fleet A alone with four depots: 5.6 points a year above the ordinary weekday.

| Fleets | Rule | Congestion, points | Against own depots | On time, % | A | B | C | A: gain | B: gain | C: gain |
|---|---|---|---|---|---|---|---|---|---|---|
| A+B | Own depots | 12.4 | - | 97.5 | 98.2 | 96.2 | - | - | - | - |
| A+B | All share | 10.9 | -1.5 (-1.7 to -1.3) | 98.9 | 99.1 | 98.5 | - | +0.92 ± 0.45 | +2.30 ± 0.58 | - |
| A+B+C | Own depots | 13.5 | - | 96.3 | 98.3 | 95.5 | 67.5 | - | - | - |
| A+B+C | Newcomers share | 13.1 | -0.4 (-0.5 to -0.2) | 96.6 | 98.3 | 96.4 | 68.3 | +0.04 ± 0.11 | +0.84 ± 0.42 | +0.80 ± 1.14 |
| A+B+C | All share | 11.8 | -1.7 (-2.0 to -1.5) | 97.9 | 99.1 | 98.6 | 69.5 | +0.85 ± 0.38 | +3.05 ± 0.77 | +2.05 ± 1.46 |

Ordinary days, congestion in points:

| Test | Fleets | Rule | Above the weekday of fleet A | Against own depots |
|---|---|---|---|---|
| Own demand, 30 chargers | A+B | Own depots | 6.5 | - |
| Own demand, 30 chargers | A+B | All share | 5.1 | -1.35 (-1.54 to -1.15) |
| Own demand, 30 chargers | A+B+C | Own depots | 7.5 | - |
| Own demand, 30 chargers | A+B+C | Newcomers share | 7.2 | -0.35 (-0.50 to -0.18) |
| Own demand, 30 chargers | A+B+C | All share | 5.9 | -1.63 (-1.87 to -1.40) |
| Fixed total demand | A+B | Own depots | -0.4 | - |
| Fixed total demand | A+B | All share | -1.1 | -0.74 (-0.88 to -0.60) |
| Fixed total demand | A+B+C | Own depots | 0.4 | - |
| Fixed total demand | A+B+C | Newcomers share | 0.3 | -0.06 (-0.16 to 0.02) |
| Fixed total demand | A+B+C | All share | -0.4 | -0.79 (-0.93 to -0.66) |
| 20 chargers per depot | A+B | Own depots | 6.5 | - |
| 20 chargers per depot | A+B | All share | 5.1 | -1.39 (-1.68 to -1.12) |
| 20 chargers per depot | A+B+C | Own depots | 7.9 | - |
| 20 chargers per depot | A+B+C | Newcomers share | 7.3 | -0.59 (-0.89 to -0.29) |
| 20 chargers per depot | A+B+C | All share | 6.0 | -1.89 (-2.27 to -1.53) |
| 1 model AV = 5 real ones | A+B+C | Own depots | 7.1 | - |
| 1 model AV = 5 real ones | A+B+C | Newcomers share | 7.0 | -0.05 (-0.33 to 0.31) |
| 1 model AV = 5 real ones | A+B+C | All share | 5.4 | -1.63 (-2.03 to -1.19) |

Sharing or building, ordinary days:

| Fleets | All share minus a 7th depot for B, points | Seconds per trip | Riders on time, points |
|---|---|---|---|
| A+B | -1.3 (-1.5 to -1.1) | 3.5 | +1.3 (1.0 to 1.6) |
| A+B+C | -1.3 (-1.5 to -1.1) | 3.5 | +1.4 (1.1 to 1.7) |

Fleet C with 1 model AV = 5 real ones, riders on time: own depots 84%, newcomers share 84%, all share 86%; gain over own depots: newcomers share +0.7 ± 1.6, all share +2.7 ± 1.2.

## Section 4: limits

Travel time capped at 6 times free flow: earthquake 641%, storm 58%.
Travel time capped at 12 times free flow: earthquake 993%, storm 89%.
Depots three times as large on the feeder: lost depot power changes riders on time in storms by -1.3 (-4.9 to 1.8) points.
