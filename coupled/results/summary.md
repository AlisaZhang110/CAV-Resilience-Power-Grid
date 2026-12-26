# Coupled simulation results

## Scenario rates used for annual weighting

| Scenario | Rows | Events / yr | Days per event | Basis |
|---|---|---|---|---|
| Rain day | 1b | 34.1 | 1 | [DOC] NOAA normals, 34.1 rain days/yr |
| Line fault (unplanned) | 9 | 3.976 | 1 | [DOC] SCE SAIFI 0.904 -> 0.124/line-yr x 32 lines |
| Planned outage | 11 | 1.37 | 1 | [DOC] SCE planned SAIFI 0.311 -> 0.043/line-yr x 32 lines |
| Major event day (storm) | 10 | 0.3743 | 1 | [DOC] 0.1834/customer-yr / 0.49 mean share interrupted |
| PSPS (WUI zone) | 12 | 0.5 | 1.5 | [DOC] 5 LA County events/yr x q = 0.10 [ASSUMPTION; q is a GAP] |
| Wildfire, 1 edge closed | 13 | 0.1108 | 10 | [DOC] column H; median closure 1-2 weeks -> 10 days |
| Wildfire, 3 edges + PSPS | 14 (+12) | 0.01598 | 1.5 | [DOC] column H; common-cause wind event; Hollywood dark too |
| Flood, 100-yr edge | 15 | 0.008 | 1 | [DOC] 0.8%/yr per SFHA edge x 1 edge |
| Flood, 500-yr regional | 16 | 0.002 | 2 | [DOC] 0.2%/yr regional AEP |
| Earthquake M>=6.7 | 18 | 0.02291 | 1 | [DOC] UCERF3 0.0305/yr x P(>=3 edges | event) = 0.75 [ASSUMPTION, table range 0.5-1.0] |
| AV fleet stall (Waymo) | 7 | 0.0831 | 1 | [DOC] column H (scenario row, ~1/yr city-wide x area factor) |

## Placement (Waymo, 15 AVs, existing depots 1, 2, 4, 5 + one candidate)

| Config | Site | Rider wait (min) | Δ wait vs base | SE | Unserved % | Mean Δ wait over hazard scenarios |
|---|---|---|---|---|---|---|
| +6 | Downtown LA | 7.246 | -0.516 | 0.105 | 0.147 | -0.484 |
| +9 | Hollywood | 7.264 | -0.497 | 0.090 | 0.132 | -0.459 |
| +8 | Mid-City | 7.424 | -0.337 | 0.101 | 0.159 | -0.444 |
| +10 | Pasadena | 7.490 | -0.272 | 0.116 | 0.159 | -0.269 |
| +3 | West Hollywood | 7.577 | -0.185 | 0.083 | 0.154 | -0.165 |
| +7 | Playa del Rey | 7.761 | -0.000 | 0.052 | 0.184 | -0.025 |
| base | (none) | 7.762 | 0.000 | 0.000 | 0.204 | 0.000 |


## Traffic: % change in congestion delay from baseline (definition: `traffic_metric.py`)

Baseline = ordinary weekday, existing 4 depots. Settings of the Dec 2026 deck (2.0 mi/kWh). The 5th-depot effect and its hours are for the model's AV share (~5.7% of vehicle miles); a 900-AV fleet is well below that.

| Hazard day, existing 4 depots | % change | 95% low | 95% high | Trips that can't finish, % |
|---|---|---|---|---|
| Earthquake (18) | +511.2 | +323.9 | +707.3 | 3.3 |
| Wildfire, 3 edges + PSPS (14) | +203.5 | +142.7 | +265.7 | 8.8 |
| Wildfire, 1 edge (13) | +54.6 | +34.2 | +79.2 | 0.0 |
| Rain day (1b) | +54.6 | +45.8 | +64.7 | 0.0 |
| Flood, 500-yr (16) | +31.8 | +28.3 | +35.6 | 19.8 |
| Major event day (10) | +28.5 | +9.9 | +52.8 | 0.0 |
| Flood, 100-yr (15) | +7.2 | +5.5 | +9.2 | 0.0 |
| PSPS (12) | +2.7 | +2.1 | +3.4 | 0.0 |
| Line fault (9) | +0.6 | -0.4 | +2.2 | 0.0 |
| Planned outage (11) | +0.2 | -0.7 | +1.5 | 0.0 |
| AV fleet stall (7) | -6.0 | -7.7 | -4.4 | 0.0 |

| 5th depot | Yearly traffic, % of baseline | 95% low | 95% high | Thousand person-hours / yr |
|---|---|---|---|---|
| Hollywood | -0.76 | -1.00 | -0.55 | -1,682 |
| Downtown LA | -0.74 | -0.98 | -0.51 | -1,642 |
| Pasadena | -0.73 | -0.99 | -0.49 | -1,617 |
| Mid-City | -0.64 | -0.88 | -0.42 | -1,426 |
| West Hollywood | -0.35 | -0.58 | -0.12 | -771 |
| Playa del Rey | -0.04 | -0.23 | +0.11 | -88 |


## Multi-fleet (Waymo 15 AVs + Tesla), annual-weighted rider wait (min)

| Tesla AVs | Config | All | Waymo | Tesla | Unserved % | Human delay | Charge queue (min/day, ordinary) |
|---|---|---|---|---|---|---|---|
| 5 | T5:universal+6 | 9.386 | 7.429 | 15.594 | 0.677 | 5.116 | 12.0 |
| 5 | T5:universal+9 | 9.468 | 7.591 | 15.414 | 0.769 | 5.114 | 19.3 |
| 5 | T5:universal+10 | 9.713 | 7.755 | 15.932 | 0.620 | 5.101 | 10.4 |
| 5 | T5:universal+8 | 9.762 | 7.767 | 16.135 | 0.739 | 5.107 | 11.1 |
| 5 | T5:exclusive+6 | 9.859 | 7.958 | 15.864 | 0.826 | 5.164 | 22.4 |
| 5 | T5:universal+3 | 9.947 | 7.856 | 16.568 | 0.435 | 5.171 | 6.7 |
| 5 | T5:shared_existing | 9.961 | 8.099 | 15.844 | 0.673 | 5.172 | 32.7 |
| 5 | T5:universal+7 | 10.049 | 8.220 | 15.883 | 0.648 | 5.166 | 17.1 |
| 5 | T5:exclusive+9 | 10.141 | 8.084 | 16.664 | 0.801 | 5.163 | 13.6 |
| 5 | T5:exclusive+7 | 10.163 | 8.126 | 16.560 | 0.971 | 5.189 | 25.1 |
| 5 | T5:exclusive+8 | 10.180 | 8.102 | 16.708 | 0.949 | 5.165 | 25.3 |
| 5 | T5:exclusive+10 | 10.195 | 7.923 | 17.405 | 1.305 | 5.158 | 21.3 |
| 5 | T5:exclusive+3 | 10.254 | 8.064 | 17.159 | 0.981 | 5.175 | 10.3 |
| 10 | T10:universal+6 | 8.930 | 7.684 | 10.678 | 0.182 | 5.329 | 25.3 |
| 10 | T10:universal+9 | 9.048 | 7.952 | 10.559 | 0.229 | 5.342 | 27.9 |
| 10 | T10:universal+8 | 9.071 | 7.977 | 10.585 | 0.235 | 5.318 | 24.0 |
| 10 | T10:universal+3 | 9.298 | 7.725 | 11.564 | 0.348 | 5.365 | 17.3 |
| 10 | T10:shared_existing | 9.347 | 8.208 | 10.960 | 0.184 | 5.353 | 67.1 |
| 10 | T10:universal+7 | 9.461 | 8.232 | 11.215 | 0.317 | 5.372 | 54.6 |
| 10 | T10:exclusive+9 | 9.514 | 7.905 | 11.742 | 0.210 | 5.390 | 74.7 |
| 10 | T10:exclusive+8 | 9.586 | 8.030 | 11.770 | 0.272 | 5.407 | 91.9 |
| 10 | T10:exclusive+6 | 9.672 | 8.123 | 11.840 | 0.227 | 5.422 | 91.1 |
| 10 | T10:universal+10 | 9.810 | 8.229 | 12.046 | 0.369 | 5.346 | 28.5 |
| 10 | T10:exclusive+7 | 9.951 | 7.908 | 12.885 | 0.307 | 5.397 | 82.0 |
| 10 | T10:exclusive+3 | 9.978 | 7.896 | 12.953 | 0.369 | 5.398 | 91.8 |
| 10 | T10:exclusive+10 | 10.288 | 7.789 | 13.871 | 0.849 | 5.413 | 108.7 |
| 15 | T15:universal+6 | 7.342 | 7.454 | 7.253 | 0.131 | 5.416 | 29.0 |
| 15 | T15:universal+9 | 7.381 | 7.514 | 7.230 | 0.132 | 5.460 | 30.2 |
| 15 | T15:universal+8 | 7.593 | 7.657 | 7.535 | 0.055 | 5.455 | 31.8 |
| 15 | T15:universal+3 | 7.743 | 8.093 | 7.382 | 0.189 | 5.499 | 40.8 |
| 15 | T15:universal+10 | 7.891 | 7.551 | 8.265 | 0.054 | 5.471 | 20.1 |
| 15 | T15:universal+7 | 7.901 | 8.155 | 7.616 | 0.148 | 5.522 | 62.3 |
| 15 | T15:shared_existing | 7.942 | 8.188 | 7.665 | 0.169 | 5.528 | 90.7 |
| 15 | T15:exclusive+6 | 8.194 | 8.201 | 8.156 | 0.256 | 5.513 | 156.3 |
| 15 | T15:exclusive+9 | 8.355 | 8.395 | 8.276 | 0.244 | 5.566 | 195.2 |
| 15 | T15:exclusive+8 | 8.367 | 8.414 | 8.313 | 0.337 | 5.552 | 151.7 |
| 15 | T15:exclusive+7 | 8.714 | 8.294 | 9.150 | 0.166 | 5.565 | 179.7 |
| 15 | T15:exclusive+3 | 8.803 | 8.549 | 9.045 | 0.170 | 5.568 | 191.5 |
| 15 | T15:exclusive+10 | 9.467 | 8.321 | 10.611 | 0.468 | 5.585 | 272.5 |

