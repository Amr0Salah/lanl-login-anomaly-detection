# Anomaly Detection Model — Isolation Forest on user-days

- User-day rows: train (days 7-17) **81,249**, test (days 18-27) **67,210**
- **v1 global** features (11): `log_events`, `hours_active`, `night_share`, `hub_share`, `log_computers`, `log_new_computers`, `log_new_single_touch`, `log_new_foreign`, `log_new_to_network`, `computers_vs_own_avg`, `new_vs_own_avg`
- **v2 personal** features (11): `log_events`, `hours_active`, `night_share`, `hub_share`, `dev_computers`, `dev_new_computers`, `dev_new_single_touch`, `dev_new_foreign`, `dev_new_to_network`, `computers_vs_own_avg`, `new_vs_own_avg`
- **v3 tuned** features (12): `log_events`, `hours_active`, `night_share`, `hub_share`, `dev_computers`, `dev_new_computers`, `dev_new_single_touch`, `dev_new_foreign`, `dev_new_to_network`, `dev_new_unmanaged`, `computers_vs_own_avg`, `new_vs_own_avg`

`dev_*` = how far today is from the user's own previous days, in standard deviations (signed log scale). A script that touches 40 new hosts every day has dev ≈ 0; a user who normally touches 0-1 and suddenly touches 10 has a large dev.
- Routine admin accounts (median ≥20 computers/day in training): **15**

## How the models were tested

Planted **115 fake lateral-movement attacks** in the test window: 25 each of [3, 5, 10, 20] new hosts on ordinary users, plus 15 attacks of 10 new hosts on *routine admin* accounts (users who normally touch ≥20 computers/day — the hardest case for a noise-reduced model). Each attack = 1-2 logons per host inside one working hour.

## Results: noise in the real alert list (top 0.1% ≈ 7 alerts/day, clean data)

| model       |   alerts |   distinct users |   alerts from U4075 |   max alerts from one user |   alerts from repeat users (≥3 days) |   alerts from routine accounts |   alerts with <2 new computers |
|:------------|---------:|-----------------:|--------------------:|---------------------------:|-------------------------------------:|-------------------------------:|-------------------------------:|
| v1 global   |       68 |               47 |                   8 |                          8 |                                   16 |                             11 |                              0 |
| v2 personal |       68 |               63 |                   0 |                          2 |                                    0 |                              0 |                             19 |
| v3 tuned    |       68 |               66 |                   0 |                          2 |                                    0 |                              0 |                              0 |

## Results: detection of planted attacks

| attack                    | v1 @top0.1%   | v1 @top0.5%   | v1 @top1.0%   | v2 @top0.1%   | v2 @top0.5%   | v2 @top1.0%   | v3 @top0.1%   | v3 @top0.5%   | v3 @top1.0%   |
|:--------------------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|
| 3 hosts                   | 0%            | 20%           | 68%           | 0%            | 28%           | 68%           | 0%            | 72%           | 96%           |
| 5 hosts                   | 0%            | 100%          | 100%          | 4%            | 100%          | 100%          | 8%            | 100%          | 100%          |
| 10 hosts                  | 76%           | 100%          | 100%          | 76%           | 100%          | 100%          | 84%           | 100%          | 100%          |
| 20 hosts                  | 96%           | 100%          | 100%          | 96%           | 100%          | 100%          | 100%          | 100%          | 100%          |
| all ordinary              | 43%           | 80%           | 92%           | 44%           | 82%           | 92%           | 48%           | 93%           | 99%           |
| 10 hosts on routine admin | 67%           | 100%          | 100%          | 20%           | 87%           | 87%           | 27%           | 87%           | 93%           |

Alert budgets: top 0.1% ≈ 7/day, 0.5% ≈ 34/day, 1% ≈ 67/day. ROC-AUC v1 global: 0.998 · ROC-AUC v2 personal: 0.998 · ROC-AUC v3 tuned: 0.999

![detection](detection_by_model.png)
![concentration](alert_concentration.png)

## Real alerts — v3 tuned model (test days 18-27, top 0.1%)

**68 alerts** from 66 users.

| user   |   day |   score |   events |   computers |   new_computers |   new_foreign | why                                                                                                                                                                                                                                                                          |
|:-------|------:|--------:|---------:|------------:|----------------:|--------------:|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| U1444  |    24 |   0.781 |      169 |          25 |              21 |            20 | new computers vs the user's own daily average (top 0.01%); new computers touched only 1-2 times, vs the user's own history (top 0.01%); new non-server computers that belong to someone else, vs the user's own history (top 0.01%)                                          |
| U8824  |    25 |   0.764 |      124 |          31 |              24 |            23 | computers touched, vs the user's own history (top 0.01%); new non-server computers that belong to someone else, vs the user's own history (top 0.01%); new computers no IT/admin account had touched before, vs the user's own history (top 0.01%)                           |
| U8693  |    23 |   0.75  |     6306 |          38 |              21 |            21 | new non-server computers that belong to someone else, vs the user's own history (top 0.01%); new computers no IT/admin account had touched before, vs the user's own history (top 0.012%); new computers vs the user's own daily average (top 0.026%)                        |
| U2486  |    18 |   0.745 |      137 |           8 |               7 |             3 | new computers vs the user's own daily average (top 0.033%); computers vs the user's own daily average (top 0.039%); new computers no IT/admin account had touched before, vs the user's own history (top 0.054%)                                                             |
| U9226  |    24 |   0.736 |       62 |          14 |              11 |             4 | computers touched, vs the user's own history (top 0.01%); computers vs the user's own daily average (top 0.014%); new non-server computers that belong to someone else, vs the user's own history (top 0.032%)                                                               |
| U7965  |    23 |   0.731 |       25 |          13 |              12 |            12 | new non-server computers that belong to someone else, vs the user's own history (top 0.01%); computers brand-new to the whole network, vs the user's own history (top 0.13%); computers vs the user's own daily average (top 0.17%)                                          |
| U5088  |    24 |   0.73  |      130 |           8 |               7 |             3 | new computers vs the user's own daily average (top 0.039%); computers vs the user's own daily average (top 0.044%); new computers touched only 1-2 times, vs the user's own history (top 0.063%)                                                                             |
| U3993  |    19 |   0.729 |       35 |          13 |               5 |             3 | computers vs the user's own daily average (top 0.01%); computers touched, vs the user's own history (top 0.065%); new non-server computers that belong to someone else, vs the user's own history (top 0.1%)                                                                 |
| U6647  |    24 |   0.727 |       64 |           9 |               8 |             2 | computers vs the user's own daily average (top 0.041%); new computers vs the user's own daily average (top 0.074%); computers never used before, vs the user's own history (top 0.17%)                                                                                       |
| U9778  |    23 |   0.72  |       25 |           7 |               7 |             1 | computers vs the user's own daily average (top 0.068%); new computers touched only 1-2 times, vs the user's own history (top 0.13%); computers touched, vs the user's own history (top 0.14%)                                                                                |
| U8254  |    22 |   0.719 |      126 |           7 |               7 |             5 | new non-server computers that belong to someone else, vs the user's own history (top 0.017%); new computers no IT/admin account had touched before, vs the user's own history (top 0.055%); new computers vs the user's own daily average (top 0.085%)                       |
| U8060  |    22 |   0.711 |    11050 |          55 |              44 |            44 | computers vs the user's own daily average (top 0.014%); new computers vs the user's own daily average (top 0.068%); new non-server computers that belong to someone else, vs the user's own history (top 0.12%)                                                              |
| U4311  |    21 |   0.707 |       61 |          10 |               7 |             6 | new non-server computers that belong to someone else, vs the user's own history (top 0.018%); computers brand-new to the whole network, vs the user's own history (top 0.021%); new computers no IT/admin account had touched before, vs the user's own history (top 0.032%) |
| U1960  |    21 |   0.704 |      223 |          10 |               9 |             0 | computers vs the user's own daily average (top 0.01%); new computers vs the user's own daily average (top 0.018%); computers touched, vs the user's own history (top 0.064%)                                                                                                 |
| U9866  |    26 |   0.702 |       27 |           8 |               8 |             1 | new computers touched only 1-2 times, vs the user's own history (top 0.037%); computers touched, vs the user's own history (top 0.14%); computers never used before, vs the user's own history (top 0.16%)                                                                   |
| U9378  |    27 |   0.694 |       43 |           7 |               6 |             0 | computers vs the user's own daily average (top 0.068%); computers touched, vs the user's own history (top 0.14%); computers never used before, vs the user's own history (top 0.24%)                                                                                         |
| U4346  |    22 |   0.687 |      187 |          11 |               7 |             4 | new non-server computers that belong to someone else, vs the user's own history (top 0.032%); new computers vs the user's own daily average (top 0.039%); computers touched, vs the user's own history (top 0.14%)                                                           |
| U3168  |    26 |   0.686 |      624 |          14 |               5 |             4 | new non-server computers that belong to someone else, vs the user's own history (top 0.046%); new computers no IT/admin account had touched before, vs the user's own history (top 0.073%); new computers vs the user's own daily average (top 0.14%)                        |
| U9901  |    24 |   0.685 |       34 |           8 |               8 |             1 | new computers touched only 1-2 times, vs the user's own history (top 0.037%); computers touched, vs the user's own history (top 0.064%); computers never used before, vs the user's own history (top 0.068%)                                                                 |
| U9831  |    21 |   0.682 |       23 |           7 |               7 |             1 | new computers touched only 1-2 times, vs the user's own history (top 0.037%); computers touched, vs the user's own history (top 0.098%); computers never used before, vs the user's own history (top 0.1%)                                                                   |

**Accounts from the manual deep-dives under v3 tuned (worst user-day, days 7-27):**

| user   |   worst day |   rank (top %) |   new computers | why                                                                                                                                                                                                                                |
|:-------|------------:|---------------:|----------------:|:-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| U8060  |          11 |          0.001 |              71 | new computers no IT/admin account had touched before, vs the user's own history (top 0.01%); new computers touched only 1-2 times, vs the user's own history (top 0.01%); computers touched, vs the user's own history (top 0.01%) |
| U5204  |          15 |          0.001 |              57 | new computers vs the user's own daily average (top 0.01%); new non-server computers that belong to someone else, vs the user's own history (top 0.01%); computers never used before, vs the user's own history (top 0.01%)         |
| U4258  |          24 |          1.031 |              15 | computers brand-new to the whole network, vs the user's own history (top 0.21%); computers vs the user's own daily average (top 0.65%); new computers vs the user's own daily average (top 1.9%)                                   |
| U4075  |          20 |          0.222 |               3 | new computers vs the user's own daily average (top 20%); events that day (top 42%); share of events at night (top 64%)                                                                                                             |

**Top 15 users by their most anomalous day (days 7-27):** U8060 (0.806), U5204 (0.799), U1444 (0.781), U788 (0.775), U5235 (0.769), U3748 (0.765), U8824 (0.764), U952 (0.760), U8693 (0.750), U5668 (0.750), U2486 (0.745), U3721 (0.744), U5558 (0.738), U1785 (0.737), U9226 (0.736)