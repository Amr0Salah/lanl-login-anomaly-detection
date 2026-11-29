# LANL Authentication Dataset – Analysis Report

## 1. Overview
- Events: **67,054,840**
- Unique users: **9,924**
- Unique computers: **14,822**
- Time span: 1 → 2419200 s  (**28.0 days**)
- Unique user→computer pairs (edges): **106,693**
- Exact duplicate rows: 0 (0.00%)
- Missing values: 0
- Time sorted ascending: True
- Avg events/sec: 27.7

## 2. Temporal patterns
- Events/day: mean 2,394,816, min 499,695 (day 5), max 3,399,808 (day 24)
- Busiest hour-of-day offset: 10 (3,874,167); quietest: 3 (1,999,281)
- Day-of-week offset (0 = first day of collection) totals: 0:10.0M, 1:11.7M, 2:12.3M, 3:11.9M, 4:9.5M, 5:5.7M, 6:5.9M
  (The real start time is unknown. Quieter days and hours may be weekends and nights.)

## 3. User behaviour
- Distinct computers per user: median 9, p90 19, p99 40, p99.9 81, max 626
- Users touching exactly 1 computer: 4.1%
- Users active on only 1 day: 198
- Top 1% of users generate **32.4%** of all events

**Top 10 users by distinct computers:**

|       |   events |   distinct_computers |   active_days |
|:------|---------:|---------------------:|--------------:|
| U4075 |    10523 |                  626 |            28 |
| U4258 |    16377 |                  182 |            27 |
| U8060 |    27791 |                  178 |            24 |
| U12   |  2676710 |                  164 |            28 |
| U5204 |     5641 |                  161 |            28 |
| U7966 |      348 |                  134 |            20 |
| U570  |    37116 |                   92 |            28 |
| U713  |    20742 |                   85 |            28 |
| U2059 |    17896 |                   82 |            28 |
| U2103 |    12653 |                   82 |            23 |

**Top 10 users by event volume:**

|       |   events |   distinct_computers |   active_days |
|:------|---------:|---------------------:|--------------:|
| U12   |  2676710 |                  164 |            28 |
| U13   |  1194429 |                   15 |            28 |
| U128  |   900805 |                    6 |            24 |
| U4148 |   796339 |                    5 |            28 |
| U60   |   696906 |                   27 |            28 |
| U112  |   656954 |                   19 |            28 |
| U77   |   596461 |                    5 |            28 |
| U124  |   571272 |                   29 |            28 |
| U438  |   513249 |                   11 |            28 |
| U156  |   487611 |                   21 |            28 |

## 4. Computer behaviour
- Distinct users per computer: median 1, p90 4, p99 48, max 5,188
- Computers used by a single user: 63.5% (the data does not confirm computer types)

**Top 10 computers by distinct users:**

|      |   events |   distinct_users |
|:-----|---------:|-----------------:|
| C200 |  1376372 |             5188 |
| C151 |  1441769 |             5115 |
| C134 |   356871 |             4644 |
| C135 |   163121 |             3925 |
| C205 |   110176 |             3042 |
| C82  |   204747 |             2393 |
| C144 |   210163 |             2327 |
| C310 |   202101 |             1957 |
| C83  |   192229 |             1937 |
| C146 |   202493 |             1899 |

## 5. Security-relevant anomaly indicators
- New user→computer edges on day 0: 42,177; median per later day: 2,144

**Largest single-day bursts of never-before-seen computers (after 7-day baseline):**

| user   |   day |   new_computers |
|:-------|------:|----------------:|
| U8060  |    11 |              71 |
| U5204  |    16 |              67 |
| U5204  |    15 |              57 |
| U4075  |    21 |              44 |
| U8060  |    22 |              44 |
| U4075  |    16 |              37 |
| U4075  |    22 |              32 |
| U4075  |    25 |              30 |
| U4075  |     8 |              30 |
| U1385  |    17 |              25 |
| U8824  |    25 |              24 |
| U4075  |    17 |              24 |
| U4075  |    14 |              23 |
| U4075  |    23 |              21 |
| U1444  |    24 |              21 |

- User-days with distinct-computer count > 4σ above the user's own mean (and ≥ 20 computers): **3** across **3** users

**Top 15 spikes:**

| user   |   day |   computers_that_day |   usual_avg |   z |
|:-------|------:|---------------------:|------------:|----:|
| U1444  |    24 |                   25 |         4.6 | 4.4 |
| U3748  |    17 |                   28 |         5.9 | 4.2 |
| U12    |     1 |                  153 |       127.8 | 4   |

**Top 15 user-hours by distinct computers reached (fast fan-out):**

| user   |   day |   hour |   computers_in_hour |
|:-------|------:|-------:|--------------------:|
| U4075  |     8 |     15 |                 151 |
| U4075  |    21 |     15 |                 145 |
| U4075  |     0 |     15 |                 144 |
| U12    |     1 |     10 |                 142 |
| U4258  |    25 |      8 |                 141 |
| U4075  |     1 |     15 |                 141 |
| U4258  |    10 |     13 |                 140 |
| U4075  |     9 |     15 |                 140 |
| U4258  |    27 |      6 |                 140 |
| U4075  |    10 |     15 |                 139 |
| U4075  |    22 |     15 |                 139 |
| U4075  |    14 |     15 |                 139 |
| U4258  |    24 |      9 |                 138 |
| U4258  |    17 |     14 |                 137 |
| U4258  |     9 |      6 |                 134 |

- 'Night' hour offsets (quietest 6): [1, 2, 3, 4, 5, 23]

**Users (≥200 events) with highest share of activity in quiet hours:**

| user   |   night_share |   events |
|:-------|--------------:|---------:|
| U3730  |         1     |      343 |
| U4096  |         1     |      246 |
| U4081  |         0.882 |      297 |
| U907   |         0.776 |      415 |
| U8439  |         0.762 |      752 |
| U8436  |         0.762 |      428 |
| U2459  |         0.762 |      860 |
| U8986  |         0.754 |      720 |
| U8428  |         0.75  |      292 |
| U9579  |         0.73  |      723 |

## Charts
![temporal](temporal.png)
![degree](user_degree.png)
![new edges](new_edges.png)