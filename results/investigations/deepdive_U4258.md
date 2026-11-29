# Deep-dive: U4258

## Profile
- Events: 16,377; distinct computers: 182; active days: 27 of 28
- First seen t=21935 (day 0), last seen t=2357379 (day 27)
- Computers by type: small group (2-9 users): 120, shared (10-99 users): 37, single-user: 13, hub/server (>=100 users): 12
- Events per computer: median 45, max 4,044 (C4913); computers touched only once: 2
- Computers where U4258 is NOT the main user: 124 of 182 (68%); distinct 'owners' of those machines: 91

## Daily timeline

|   day |   events |   computers |   new_computers |   first_hour |   last_hour |
|------:|---------:|------------:|----------------:|-------------:|------------:|
|     0 |      204 |          11 |              11 |            6 |          17 |
|     1 |      962 |         126 |             116 |            4 |          22 |
|     2 |      574 |         129 |               7 |            0 |          16 |
|     3 |      235 |          11 |               0 |            4 |          17 |
|     4 |      320 |          15 |               1 |            6 |          17 |
|     6 |       44 |           9 |               0 |            7 |           7 |
|     7 |       34 |           9 |               0 |            6 |           7 |
|     8 |      497 |         123 |               3 |            5 |          22 |
|     9 |     1468 |         141 |              14 |            0 |          16 |
|    10 |     1568 |         142 |               3 |            5 |          22 |
|    11 |      316 |          13 |               0 |            0 |          23 |
|    12 |       75 |           9 |               0 |            1 |          23 |
|    13 |       57 |           2 |               0 |            1 |          22 |
|    14 |      398 |          14 |               1 |            0 |          23 |
|    15 |     1015 |         138 |               2 |            1 |          23 |
|    16 |      585 |         115 |               0 |            1 |          17 |
|    17 |     1045 |         141 |               3 |            6 |          16 |
|    18 |      423 |          22 |               1 |            5 |          23 |
|    19 |       96 |           5 |               0 |            0 |           8 |
|    20 |       60 |          10 |               0 |            8 |          18 |
|    21 |      510 |         135 |               0 |            6 |          21 |
|    22 |     1878 |         144 |               4 |            5 |          22 |
|    23 |      828 |         139 |               0 |            0 |          21 |
|    24 |     1058 |         157 |              15 |            5 |          16 |
|    25 |     1322 |         143 |               0 |            6 |          22 |
|    26 |      100 |          11 |               0 |            0 |           8 |
|    27 |      705 |         141 |               1 |            4 |           6 |

## Time-of-day profile
- Top hours: 8h:2245, 6h:2143, 9h:1757, 16h:1720, 4h:1051
- Share of events in quiet hours (23–05): 11.4%
- Most common second-of-day values (repeat across days ⇒ scheduled job): 06:27:42 ×105, 06:27:43 ×71, 06:27:41 ×66, 08:01:13 ×66, 08:01:14 ×61
- Most common gaps between events (s): 1s ×3513, 2s ×619, 3s ×190, 4s ×168, 6s ×119

## Burst anatomy — day 24 (15 never-before-seen computers)
- New computers reached between 9h and 15h (355 min span); median gap between new hosts: 94s
- Type of newly reached hosts: small group (2-9 users): 8, single-user: 6, hub/server (>=100 users): 1
- Hosts that were themselves brand-new to the whole network that day: 13
- Hosts never touched again by U4258 after the burst: 1

| computer   |       t | hh:mm   | type                     |   users_on_host | main_user   | host_new_to_network   |   U4258_events_on_it_later |
|:-----------|--------:|:--------|:-------------------------|----------------:|:------------|:----------------------|---------------------------:|
| C14560     | 2106371 | 09:06   | small group (2-9 users)  |               3 | U5434       | False                 |                          5 |
| C1799      | 2107424 | 09:23   | hub/server (>=100 users) |             136 | U1625       | False                 |                          0 |
| C14697     | 2124683 | 14:11   | single-user              |               1 | U4258       | True                  |                          7 |
| C14698     | 2124725 | 14:12   | small group (2-9 users)  |               4 | U8930       | True                  |                          8 |
| C14699     | 2124755 | 14:12   | small group (2-9 users)  |               2 | U4258       | True                  |                          6 |
| C14700     | 2124881 | 14:14   | small group (2-9 users)  |               2 | U6420       | True                  |                          6 |
| C14702     | 2125218 | 14:20   | single-user              |               1 | U4258       | True                  |                          5 |
| C14703     | 2125234 | 14:20   | single-user              |               1 | U4258       | True                  |                          5 |
| C14704     | 2125296 | 14:21   | single-user              |               1 | U4258       | True                  |                          7 |
| C14705     | 2125592 | 14:26   | small group (2-9 users)  |               2 | U4258       | True                  |                          9 |
| C14706     | 2125623 | 14:27   | small group (2-9 users)  |               2 | U5308       | True                  |                         19 |
| C14715     | 2126656 | 14:44   | single-user              |               1 | U4258       | True                  |                          8 |
| C14717     | 2126704 | 14:45   | small group (2-9 users)  |               2 | U6086       | True                  |                         10 |
| C14718     | 2126755 | 14:45   | single-user              |               1 | U4258       | True                  |                          9 |
| C14725     | 2127659 | 15:00   | small group (2-9 users)  |               2 | U4490       | True                  |                          7 |

## Peer accounts (overlap on non-hub computers)
Accounts that share many of the same machines may be the same team/tool (e.g. another admin account).

| user   |   shared_computers |   their_total_computers |
|:-------|-------------------:|------------------------:|
| U5204  |                107 |                     161 |
| U3694  |                 23 |                      44 |
| U7926  |                 14 |                      32 |
| U2217  |                 13 |                      30 |
| U8670  |                 12 |                      33 |
| U8923  |                 12 |                      21 |
| U3342  |                 11 |                      29 |
| U7116  |                 11 |                      26 |

![U4258](deepdive_U4258.png)