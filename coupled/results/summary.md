# Coupled simulation results

## Scenario rates used for annual weighting

| Scenario | Rows | Events / yr | Days per event | Basis |
|---|---|---|---|---|
| Rain day | 1b | 34.1 | 1 | [DOC] NOAA normals, 34.1 rain days/yr |
| Line fault (unplanned) | 9 | 3.976 | 1 | [DOC] SCE SAIFI 0.904 -> 0.124/line-yr x 32 lines |
| Planned outage | 11 | 1.37 | 1 | [DOC] SCE planned SAIFI 0.311 -> 0.043/line-yr x 32 lines |
| Major event day (storm) | 10 | 0.3743 | 1 | [DOC] 0.1834/customer-yr / 0.49 mean share interrupted |
| PSPS (WUI zone, SCE / PWP part) | 12 | 0.5 | 1.5 | [DOC] 5 LA County events/yr x q = 0.10 [ASSUMPTION; q is a GAP] |
| Wildfire, 1 edge closed | 13 | 0.1108 | 10 | [DOC] column H; median closure 1-2 weeks -> 10 days |
| Wildfire, 3 edges + PSPS | 14 (+12) | 0.01598 | 1.5 | [DOC] column H; common-cause wind event |
| Flood, 100-yr edge | 15 | 0.008 | 1 | [DOC] 0.8%/yr per SFHA edge x 1 edge |
| Flood, 500-yr regional | 16 | 0.002 | 2 | [DOC] 0.2%/yr regional AEP |
| Earthquake M>=6.7 | 18 | 0.02291 | 1 | [DOC] UCERF3 0.0305/yr x P(>=3 edges | event) = 0.75 [ASSUMPTION, table range 0.5-1.0] |
| AV fleet stall (Waymo) | 7 | 0.0831 | 1 | [DOC] column H (scenario row, ~1/yr city-wide x area factor) |

## Placement (Waymo, 15 AVs, existing depots 1, 2, 4, 5 + one candidate)

| Config | Site | Rider wait (min) | Δ wait vs base | SE | Unserved % | Human delay (min/trip) | Δ human delay | Mean Δ wait over hazard scenarios |
|---|---|---|---|---|---|---|---|---|
| +6 | Downtown LA | 6.973 | -0.404 | 0.094 | 0.190 | 5.069 | -0.038 | -0.352 |
| +9 | Hollywood | 7.058 | -0.318 | 0.081 | 0.175 | 5.071 | -0.036 | -0.289 |
| +8 | Mid-City | 7.161 | -0.216 | 0.100 | 0.185 | 5.069 | -0.038 | -0.296 |
| +10 | Pasadena | 7.183 | -0.194 | 0.103 | 0.169 | 5.077 | -0.031 | -0.158 |
| +3 | West Hollywood | 7.331 | -0.045 | 0.095 | 0.201 | 5.095 | -0.012 | 0.017 |
| +7 | Playa del Rey | 7.376 | -0.001 | 0.057 | 0.218 | 5.100 | -0.008 | 0.018 |
| base | (none) | 7.377 | 0.000 | 0.000 | 0.214 | 5.107 | 0.000 | 0.000 |


## Multi-fleet (Waymo 15 AVs + Tesla), annual-weighted rider wait (min)

| Tesla AVs | Config | All | Waymo | Tesla | Unserved % | Human delay | Charge queue (min/day, ordinary) |
|---|---|---|---|---|---|---|---|
| 5 | T5:universal+9 | 8.970 | 7.032 | 15.057 | 0.504 | 5.095 | 4.9 |
| 5 | T5:universal+6 | 8.985 | 7.070 | 15.024 | 0.596 | 5.098 | 4.4 |
| 5 | T5:universal+3 | 9.271 | 7.167 | 15.944 | 0.534 | 5.154 | 1.5 |
| 5 | T5:universal+10 | 9.310 | 7.362 | 15.478 | 0.444 | 5.099 | 3.2 |
| 5 | T5:universal+8 | 9.475 | 7.427 | 15.925 | 0.506 | 5.103 | 3.3 |
| 5 | T5:universal+7 | 9.670 | 7.670 | 16.020 | 0.562 | 5.154 | 5.8 |
| 5 | T5:exclusive+6 | 9.712 | 8.009 | 15.064 | 0.624 | 5.156 | 8.3 |
| 5 | T5:exclusive+7 | 9.723 | 7.782 | 15.859 | 0.922 | 5.157 | 7.6 |
| 5 | T5:shared_existing | 9.840 | 7.834 | 16.197 | 0.563 | 5.162 | 11.7 |
| 5 | T5:exclusive+10 | 9.844 | 7.687 | 16.691 | 1.013 | 5.132 | 5.0 |
| 5 | T5:exclusive+9 | 9.858 | 7.932 | 15.953 | 0.718 | 5.163 | 6.4 |
| 5 | T5:exclusive+8 | 9.885 | 7.986 | 15.875 | 0.838 | 5.147 | 4.7 |
| 5 | T5:exclusive+3 | 9.979 | 8.010 | 16.225 | 0.715 | 5.175 | 5.7 |
| 10 | T10:universal+9 | 8.412 | 7.266 | 10.012 | 0.097 | 5.301 | 8.2 |
| 10 | T10:universal+6 | 8.439 | 7.139 | 10.331 | 0.096 | 5.317 | 9.2 |
| 10 | T10:universal+8 | 8.574 | 7.470 | 10.110 | 0.074 | 5.309 | 10.4 |
| 10 | T10:universal+3 | 8.870 | 7.913 | 10.199 | 0.097 | 5.359 | 6.7 |
| 10 | T10:universal+7 | 8.876 | 7.790 | 10.385 | 0.093 | 5.362 | 11.0 |
| 10 | T10:shared_existing | 8.944 | 7.881 | 10.422 | 0.161 | 5.370 | 20.1 |
| 10 | T10:exclusive+6 | 9.221 | 7.677 | 11.406 | 0.233 | 5.415 | 18.4 |
| 10 | T10:exclusive+8 | 9.294 | 8.078 | 10.990 | 0.049 | 5.397 | 13.9 |
| 10 | T10:universal+10 | 9.304 | 7.858 | 11.334 | 0.072 | 5.330 | 5.4 |
| 10 | T10:exclusive+9 | 9.352 | 7.810 | 11.495 | 0.163 | 5.371 | 27.9 |
| 10 | T10:exclusive+3 | 9.679 | 7.837 | 12.283 | 0.192 | 5.394 | 16.4 |
| 10 | T10:exclusive+7 | 9.870 | 8.033 | 12.481 | 0.441 | 5.397 | 20.0 |
| 10 | T10:exclusive+10 | 9.875 | 7.727 | 12.955 | 0.210 | 5.392 | 17.0 |
| 15 | T15:universal+9 | 7.068 | 7.165 | 6.972 | 0.061 | 5.414 | 12.4 |
| 15 | T15:universal+6 | 7.272 | 7.387 | 7.145 | 0.061 | 5.443 | 11.4 |
| 15 | T15:universal+8 | 7.290 | 7.368 | 7.228 | 0.042 | 5.441 | 13.3 |
| 15 | T15:universal+10 | 7.540 | 7.519 | 7.564 | 0.024 | 5.444 | 6.3 |
| 15 | T15:universal+3 | 7.540 | 7.944 | 7.110 | 0.061 | 5.478 | 10.1 |
| 15 | T15:shared_existing | 7.644 | 8.036 | 7.211 | 0.081 | 5.504 | 30.6 |
| 15 | T15:exclusive+6 | 7.725 | 7.846 | 7.580 | 0.116 | 5.526 | 25.3 |
| 15 | T15:universal+7 | 7.743 | 8.026 | 7.428 | 0.100 | 5.522 | 20.4 |
| 15 | T15:exclusive+9 | 8.051 | 8.032 | 8.030 | 0.116 | 5.539 | 32.0 |
| 15 | T15:exclusive+8 | 8.154 | 7.964 | 8.355 | 0.119 | 5.551 | 22.9 |
| 15 | T15:exclusive+7 | 8.177 | 7.976 | 8.397 | 0.136 | 5.537 | 31.7 |
| 15 | T15:exclusive+3 | 8.212 | 8.020 | 8.408 | 0.062 | 5.529 | 35.7 |
| 15 | T15:exclusive+10 | 8.911 | 7.743 | 10.091 | 0.319 | 5.576 | 40.5 |

