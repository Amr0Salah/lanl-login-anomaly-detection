# v1-v3 comparison after the `new_foreign` fix

**Days 18-27 were used to choose the original v3, so this is not an independent test.** For the final test on days 42-69, see `results/evaluation/`.

- User-days: **81,249** for training (days 7-17) and **67,210** for comparison (days 18-27)
- **v1 global** features (11): `log_events`, `hours_active`, `night_share`, `hub_share`, `log_computers`, `log_new_computers`, `log_new_single_touch`, `log_new_foreign`, `log_new_to_network`, `computers_vs_own_avg`, `new_vs_own_avg`
- **v2 personal** features (11): `log_events`, `hours_active`, `night_share`, `hub_share`, `dev_computers`, `dev_new_computers`, `dev_new_single_touch`, `dev_new_foreign`, `dev_new_to_network`, `computers_vs_own_avg`, `new_vs_own_avg`
- **v3 tuned** features (12): `log_events`, `hours_active`, `night_share`, `hub_share`, `dev_computers`, `dev_new_computers`, `dev_new_single_touch`, `dev_new_foreign`, `dev_new_to_network`, `dev_new_unmanaged`, `computers_vs_own_avg`, `new_vs_own_avg`

Owners, hubs and routine accounts for each day use only earlier days. `new_foreign` counts new non-hub computers with **another likely owner**. This is an estimate and does not include computers with an unknown owner.

## How the models were tested

**115 simulated lateral-movement attacks** were added: 25 each with [3, 5, 10, 20] new computers on ordinary users, and 15 with 10 new computers on routine accounts. Each computer has 1-2 logins, all within one hour. Here, "routine" means the original fixed group, so the attacks match the original test. Their administrator role is not confirmed.

## Results: noise in the real alert list (top 0.1%, no simulated attacks)

| model       |   alerts |   distinct users |   alerts from U4075 |   max alerts from one user |   alerts from repeat users (≥3 days) |   alerts from routine accounts |   alerts with <2 new computers |
|:------------|---------:|-----------------:|--------------------:|---------------------------:|-------------------------------------:|-------------------------------:|-------------------------------:|
| v1 global   |       68 |               48 |                   9 |                          9 |                                   17 |                             12 |                              0 |
| v2 personal |       68 |               65 |                   0 |                          2 |                                    0 |                              0 |                             11 |
| v3 tuned    |       68 |               65 |                   1 |                          2 |                                    0 |                              1 |                              0 |

## Results: detection of planted attacks

| attack                       | v1 @top0.1%   | v1 @top0.5%   | v1 @top1.0%   | v2 @top0.1%   | v2 @top0.5%   | v2 @top1.0%   | v3 @top0.1%   | v3 @top0.5%   | v3 @top1.0%   |
|:-----------------------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|:--------------|
| 3 hosts                      | 0%            | 44%           | 96%           | 0%            | 44%           | 92%           | 0%            | 72%           | 100%          |
| 5 hosts                      | 0%            | 100%          | 100%          | 12%           | 100%          | 100%          | 12%           | 100%          | 100%          |
| 10 hosts                     | 84%           | 100%          | 100%          | 88%           | 100%          | 100%          | 88%           | 100%          | 100%          |
| 20 hosts                     | 96%           | 100%          | 100%          | 100%          | 100%          | 100%          | 100%          | 100%          | 100%          |
| all ordinary                 | 45%           | 86%           | 99%           | 50%           | 86%           | 98%           | 50%           | 93%           | 100%          |
| 10 hosts on routine accounts | 73%           | 100%          | 100%          | 27%           | 87%           | 93%           | 27%           | 87%           | 100%          |

ROC-AUC: v1 global 0.999, v2 personal 0.999, v3 tuned 0.999

## Old and fixed methods on the same attacks

These results use the original 115 attacks (seed 42).

| model       | attack group                 |   alert limit (%) | old   | fixed   |
|:------------|:-----------------------------|------------------:|:------|:--------|
| v1 global   | 10 hosts on routine accounts |               0.1 | 67%   | 73%     |
| v1 global   | 10 hosts on routine accounts |               0.5 | 100%  | 100%    |
| v1 global   | 10 hosts on routine accounts |               1   | 100%  | 100%    |
| v1 global   | 3 hosts                      |               0.1 | 0%    | 0%      |
| v1 global   | 3 hosts                      |               0.5 | 20%   | 44%     |
| v1 global   | 3 hosts                      |               1   | 68%   | 96%     |
| v1 global   | all ordinary                 |               0.1 | 43%   | 45%     |
| v1 global   | all ordinary                 |               0.5 | 80%   | 86%     |
| v1 global   | all ordinary                 |               1   | 92%   | 99%     |
| v2 personal | 10 hosts on routine accounts |               0.1 | 20%   | 27%     |
| v2 personal | 10 hosts on routine accounts |               0.5 | 87%   | 87%     |
| v2 personal | 10 hosts on routine accounts |               1   | 87%   | 93%     |
| v2 personal | 3 hosts                      |               0.1 | 0%    | 0%      |
| v2 personal | 3 hosts                      |               0.5 | 28%   | 44%     |
| v2 personal | 3 hosts                      |               1   | 64%   | 92%     |
| v2 personal | all ordinary                 |               0.1 | 44%   | 50%     |
| v2 personal | all ordinary                 |               0.5 | 82%   | 86%     |
| v2 personal | all ordinary                 |               1   | 91%   | 98%     |
| v3 tuned    | 10 hosts on routine accounts |               0.1 | 27%   | 27%     |
| v3 tuned    | 10 hosts on routine accounts |               0.5 | 87%   | 87%     |
| v3 tuned    | 10 hosts on routine accounts |               1   | 93%   | 100%    |
| v3 tuned    | 3 hosts                      |               0.1 | 0%    | 0%      |
| v3 tuned    | 3 hosts                      |               0.5 | 72%   | 72%     |
| v3 tuned    | 3 hosts                      |               1   | 96%   | 100%    |
| v3 tuned    | all ordinary                 |               0.1 | 48%   | 50%     |
| v3 tuned    | all ordinary                 |               0.5 | 93%   | 93%     |
| v3 tuned    | all ordinary                 |               1   | 99%   | 100%    |

This table shows the average across 5 attack seeds, including the original. The lowest and highest results are in brackets.

| model       | attack group                 |   alert limit (%) | old              | fixed            |
|:------------|:-----------------------------|------------------:|:-----------------|:-----------------|
| v1 global   | 10 hosts on routine accounts |               0.1 | 67% (67%-67%)    | 71% (67%-73%)    |
| v1 global   | 10 hosts on routine accounts |               0.5 | 100% (100%-100%) | 100% (100%-100%) |
| v1 global   | 10 hosts on routine accounts |               1   | 100% (100%-100%) | 100% (100%-100%) |
| v1 global   | 3 hosts                      |               0.1 | 1% (0%-4%)       | 1% (0%-4%)       |
| v1 global   | 3 hosts                      |               0.5 | 31% (20%-40%)    | 53% (44%-56%)    |
| v1 global   | 3 hosts                      |               1   | 70% (64%-76%)    | 92% (88%-96%)    |
| v1 global   | all ordinary                 |               0.1 | 44% (43%-45%)    | 46% (45%-47%)    |
| v1 global   | all ordinary                 |               0.5 | 83% (80%-85%)    | 88% (86%-89%)    |
| v1 global   | all ordinary                 |               1   | 93% (91%-94%)    | 98% (97%-99%)    |
| v2 personal | 10 hosts on routine accounts |               0.1 | 7% (0%-20%)      | 27% (27%-27%)    |
| v2 personal | 10 hosts on routine accounts |               0.5 | 87% (87%-87%)    | 87% (87%-87%)    |
| v2 personal | 10 hosts on routine accounts |               1   | 87% (87%-87%)    | 93% (93%-93%)    |
| v2 personal | 3 hosts                      |               0.1 | 1% (0%-4%)       | 1% (0%-4%)       |
| v2 personal | 3 hosts                      |               0.5 | 34% (20%-44%)    | 58% (44%-72%)    |
| v2 personal | 3 hosts                      |               1   | 66% (52%-72%)    | 91% (84%-96%)    |
| v2 personal | all ordinary                 |               0.1 | 47% (44%-48%)    | 50% (49%-51%)    |
| v2 personal | all ordinary                 |               0.5 | 81% (77%-83%)    | 88% (86%-91%)    |
| v2 personal | all ordinary                 |               1   | 91% (88%-92%)    | 98% (95%-99%)    |
| v3 tuned    | 10 hosts on routine accounts |               0.1 | 27% (27%-27%)    | 36% (27%-47%)    |
| v3 tuned    | 10 hosts on routine accounts |               0.5 | 87% (87%-87%)    | 87% (87%-87%)    |
| v3 tuned    | 10 hosts on routine accounts |               1   | 89% (87%-93%)    | 100% (100%-100%) |
| v3 tuned    | 3 hosts                      |               0.1 | 1% (0%-4%)       | 1% (0%-4%)       |
| v3 tuned    | 3 hosts                      |               0.5 | 68% (52%-76%)    | 75% (68%-84%)    |
| v3 tuned    | 3 hosts                      |               1   | 97% (92%-100%)   | 97% (92%-100%)   |
| v3 tuned    | all ordinary                 |               0.1 | 49% (48%-50%)    | 51% (48%-53%)    |
| v3 tuned    | all ordinary                 |               0.5 | 91% (87%-93%)    | 94% (91%-96%)    |
| v3 tuned    | all ordinary                 |               1   | 99% (98%-100%)   | 99% (98%-100%)   |

Real alerts in the top 0.1%:

| method   | model       |   alerts |   distinct users |   alerts from U4075 |   max alerts from one user |   alerts from repeat users (≥3 days) |   alerts from routine accounts |   alerts with <2 new computers |
|:---------|:------------|---------:|-----------------:|--------------------:|---------------------------:|-------------------------------------:|-------------------------------:|-------------------------------:|
| old      | v1 global   |       68 |               47 |                   8 |                          8 |                                   16 |                             11 |                              0 |
| old      | v2 personal |       68 |               63 |                   0 |                          2 |                                    0 |                              0 |                             19 |
| old      | v3 tuned    |       68 |               66 |                   0 |                          2 |                                    0 |                              0 |                              0 |
| fixed    | v1 global   |       68 |               48 |                   9 |                          9 |                                   17 |                             12 |                              0 |
| fixed    | v2 personal |       68 |               65 |                   0 |                          2 |                                    0 |                              0 |                             11 |
| fixed    | v3 tuned    |       68 |               65 |                   1 |                          2 |                                    0 |                              1 |                              0 |

v3: 48 of its 68 alerts after the fix were also in its 68 alerts from the old method. 20 are new, and 20 are no longer alerts.

![Simulated attacks caught](detection_by_model.png)
![Users with the most alerts](alert_concentration.png)

## Real alerts: v3 tuned (days 18-27, top 0.1%)

**68 alerts** from 65 users. An alert is a reason to investigate, not proof of an attack.

| user   |   day |   score |   events |   computers |   new_computers |   new_foreign |   new_unknown_owner | why                                                                                                                                                                                                                                                                 |
|:-------|------:|--------:|---------:|------------:|----------------:|--------------:|--------------------:|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| U1444  |    24 |   0.777 |      169 |          25 |              21 |            17 |                   3 | new computers, compared with the user's average (top 0.01%); new computers with 1-2 logins, compared with the user's earlier days (top 0.01%); new computers with another likely owner, compared with the user's earlier days (top 0.01%)                           |
| U8693  |    23 |   0.76  |     6306 |          38 |              21 |            18 |                   3 | new computers with another likely owner, compared with the user's earlier days (top 0.01%); new computers, compared with the user's average (top 0.026%); computers used, compared with the user's average (top 0.027%)                                             |
| U8824  |    25 |   0.76  |      124 |          31 |              24 |            20 |                   3 | computers used, compared with the user's earlier days (top 0.01%); new computers with another likely owner, compared with the user's earlier days (top 0.01%); new computers with 1-2 logins, compared with the user's earlier days (top 0.016%)                    |
| U9778  |    23 |   0.735 |       25 |           7 |               7 |             0 |                   1 | new computers with no earlier routine-account login, compared with the user's earlier days (top 0.054%); computers used, compared with the user's average (top 0.068%); new computers with 1-2 logins, compared with the user's earlier days (top 0.13%)            |
| U2486  |    18 |   0.722 |      137 |           8 |               7 |             1 |                   2 | new computers, compared with the user's average (top 0.033%); computers used, compared with the user's average (top 0.039%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.089%)                                |
| U5088  |    24 |   0.712 |      130 |           8 |               7 |             0 |                   3 | new computers, compared with the user's average (top 0.039%); computers used, compared with the user's average (top 0.044%); new computers with 1-2 logins, compared with the user's earlier days (top 0.063%)                                                      |
| U6647  |    24 |   0.702 |       64 |           9 |               8 |             0 |                   1 | computers used, compared with the user's average (top 0.041%); new computers, compared with the user's average (top 0.074%); new computers, compared with the user's earlier days (top 0.17%)                                                                       |
| U9831  |    21 |   0.701 |       23 |           7 |               7 |             0 |                   1 | new computers with 1-2 logins, compared with the user's earlier days (top 0.037%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.039%); computers used, compared with the user's earlier days (top 0.098%)      |
| U7965  |    23 |   0.701 |       25 |          13 |              12 |             1 |                  11 | computers first seen in the data that day, compared with the user's earlier days (top 0.13%); computers used, compared with the user's average (top 0.17%); new computers with 1-2 logins, compared with the user's earlier days (top 0.36%)                        |
| U8060  |    22 |   0.7   |    11050 |          55 |              44 |            36 |                   8 | computers used, compared with the user's average (top 0.014%); new computers, compared with the user's average (top 0.068%); new computers with another likely owner, compared with the user's earlier days (top 0.21%)                                             |
| U3993  |    19 |   0.698 |       35 |          13 |               5 |             0 |                   3 | computers used, compared with the user's average (top 0.01%); computers used, compared with the user's earlier days (top 0.065%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.21%)                            |
| U9866  |    26 |   0.697 |       27 |           8 |               8 |             0 |                   1 | new computers with 1-2 logins, compared with the user's earlier days (top 0.037%); computers used, compared with the user's earlier days (top 0.14%); new computers, compared with the user's earlier days (top 0.16%)                                              |
| U1960  |    21 |   0.697 |      223 |          10 |               9 |             0 |                   0 | computers used, compared with the user's average (top 0.01%); new computers, compared with the user's average (top 0.018%); computers used, compared with the user's earlier days (top 0.064%)                                                                      |
| U9226  |    24 |   0.692 |       62 |          14 |              11 |             0 |                   3 | computers used, compared with the user's earlier days (top 0.01%); computers used, compared with the user's average (top 0.014%); new computers, compared with the user's average (top 0.16%)                                                                       |
| U9378  |    27 |   0.691 |       43 |           7 |               6 |             0 |                   0 | computers used, compared with the user's average (top 0.068%); computers used, compared with the user's earlier days (top 0.14%); new computers, compared with the user's earlier days (top 0.24%)                                                                  |
| U8254  |    22 |   0.69  |      126 |           7 |               7 |             1 |                   4 | new computers, compared with the user's average (top 0.085%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.098%); computers first seen in the data that day, compared with the user's earlier days (top 0.13%) |
| U9581  |    22 |   0.686 |       20 |           8 |               2 |             0 |                   1 | share of logins at hours 23 and 0-5 (top 1.1%); computers used, compared with the user's earlier days (top 7.9%); share of logins to hubs (top 9.7%)                                                                                                                |
| U3993  |    24 |   0.675 |       63 |          15 |               4 |             3 |                   1 | computers used, compared with the user's average (top 0.01%); new computers with another likely owner, compared with the user's earlier days (top 0.047%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.2%)    |
| U4346  |    22 |   0.674 |      187 |          11 |               7 |             2 |                   2 | new computers, compared with the user's average (top 0.039%); computers used, compared with the user's earlier days (top 0.14%); new computers, compared with the user's earlier days (top 0.16%)                                                                   |
| U9702  |    18 |   0.671 |       21 |           8 |               8 |             0 |                   1 | new computers with 1-2 logins, compared with the user's earlier days (top 0.037%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.054%); computers used, compared with the user's earlier days (top 0.14%)       |

**Investigated accounts (highest-scoring user-day, days 7-27).** Days 7-17 were used for training.

| user   |   day |   rank (top %) |   new computers | why                                                                                                                                                                                                                                                                                   |
|:-------|------:|---------------:|----------------:|:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| U8060  |    11 |          0.001 |              71 | new computers with 1-2 logins, compared with the user's earlier days (top 0.01%); new computers with another likely owner, compared with the user's earlier days (top 0.01%); computers used, compared with the user's earlier days (top 0.01%)                                       |
| U5204  |    15 |          0.001 |              57 | new computers, compared with the user's average (top 0.01%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.01%); new computers, compared with the user's earlier days (top 0.01%)                                                 |
| U4258  |    24 |          1.077 |              15 | computers first seen in the data that day, compared with the user's earlier days (top 0.21%); computers used, compared with the user's average (top 0.65%); new computers, compared with the user's average (top 1.9%)                                                                |
| U4075  |    21 |          0.194 |              44 | new computers with another likely owner, compared with the user's earlier days (top 0.022%); new computers with no earlier routine-account login, compared with the user's earlier days (top 0.22%); new computers with 1-2 logins, compared with the user's earlier days (top 0.29%) |
