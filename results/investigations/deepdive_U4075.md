# Deep-dive: U4075

## Profile
- Events: 10,523; distinct computers: 626; active days: 28 of 28
- First seen t=7255 (day 0), last seen t=2403007 (day 27)
- Computers by type: small group (2-9 users): 554, single-user: 54, shared (10-99 users): 11, hub/server (>=100 users): 7
- Events per computer: median 2, max 4,665 (C4692); computers touched only once: 192
- Computers where U4075 is NOT the main user: 555 of 626 (89%); distinct 'owners' of those machines: 482

## Daily timeline

|   day |   events |   computers |   new_computers |   first_hour |   last_hour |
|------:|---------:|------------:|----------------:|-------------:|------------:|
|     0 |      597 |         145 |             145 |            2 |          15 |
|     1 |      368 |         143 |              34 |            2 |          15 |
|     2 |      305 |         124 |              19 |            2 |          15 |
|     3 |      479 |         116 |              14 |            2 |          15 |
|     4 |      386 |         122 |              27 |            2 |          15 |
|     5 |      262 |         119 |               7 |            2 |          15 |
|     6 |      403 |         123 |               7 |            2 |          15 |
|     7 |      390 |         128 |               9 |            2 |          15 |
|     8 |      371 |         152 |              30 |            2 |          15 |
|     9 |      363 |         141 |              19 |            2 |          15 |
|    10 |      411 |         140 |              21 |            2 |          15 |
|    11 |      520 |         132 |              11 |            2 |          15 |
|    12 |      311 |         120 |               5 |            2 |          15 |
|    13 |      275 |         113 |               1 |            2 |          15 |
|    14 |      468 |         140 |              23 |            2 |          15 |
|    15 |      348 |         135 |              18 |            2 |          16 |
|    16 |      392 |         146 |              37 |            2 |          19 |
|    17 |      268 |         113 |              24 |            2 |          15 |
|    18 |      244 |          96 |              11 |            2 |          18 |
|    19 |      247 |         104 |               5 |            2 |          15 |
|    20 |      132 |          58 |               3 |            2 |          15 |
|    21 |      355 |         146 |              44 |            2 |          16 |
|    22 |      346 |         140 |              32 |            2 |          15 |
|    23 |      384 |         120 |              21 |            2 |          15 |
|    24 |      556 |         119 |              19 |            2 |          18 |
|    25 |      499 |         134 |              30 |            2 |          18 |
|    26 |      363 |         111 |               7 |            2 |          15 |
|    27 |      480 |         112 |               3 |            2 |          19 |

## Time-of-day profile
- Top hours: 15h:9867, 17h:223, 2h:193, 16h:114, 18h:69
- Share of events in quiet hours (23–05): 1.8%
- Most common second-of-day values (repeat across days ⇒ scheduled job): 15:09:17 ×39, 15:09:54 ×39, 15:09:16 ×37, 15:04:11 ×34, 15:10:24 ×33
- Most common gaps between events (s): 1s ×2225, 2s ×602, 3s ×360, 4s ×301, 5s ×205

## Burst anatomy — day 21 (44 never-before-seen computers)
- New computers reached between 15h and 15h (8 min span); median gap between new hosts: 9s
- Type of newly reached hosts: small group (2-9 users): 41, single-user: 2, shared (10-99 users): 1
- Hosts that were themselves brand-new to the whole network that day: 10
- Hosts never touched again by U4075 after the burst: 38

| computer   |       t | hh:mm   | type                    |   users_on_host | main_user   | host_new_to_network   |   U4075_events_on_it_later |
|:-----------|--------:|:--------|:------------------------|----------------:|:------------|:----------------------|---------------------------:|
| C959       | 1868456 | 15:00   | small group (2-9 users) |               2 | U815        | False                 |                          0 |
| C14310     | 1868497 | 15:01   | single-user             |               1 | U4075       | True                  |                          0 |
| C2022      | 1868500 | 15:01   | small group (2-9 users) |               2 | U1836       | False                 |                         11 |
| C7990      | 1868502 | 15:01   | small group (2-9 users) |               2 | U5513       | False                 |                          0 |
| C8590      | 1868521 | 15:02   | small group (2-9 users) |               2 | U2938       | False                 |                          8 |
| C11413     | 1868532 | 15:02   | small group (2-9 users) |               2 | U1937       | False                 |                          0 |
| C11999     | 1868568 | 15:02   | small group (2-9 users) |               6 | U8928       | False                 |                          0 |
| C6910      | 1868582 | 15:03   | small group (2-9 users) |               2 | U6028       | False                 |                          0 |
| C8457      | 1868606 | 15:03   | small group (2-9 users) |               2 | U4084       | False                 |                         13 |
| C1272      | 1868606 | 15:03   | small group (2-9 users) |               2 | U1115       | False                 |                          0 |
| C11782     | 1868606 | 15:03   | small group (2-9 users) |               5 | U906        | False                 |                          0 |
| C14277     | 1868617 | 15:03   | small group (2-9 users) |               2 | U9843       | True                  |                          0 |
| C7853      | 1868629 | 15:03   | small group (2-9 users) |               3 | U1937       | False                 |                          0 |
| C7093      | 1868636 | 15:03   | small group (2-9 users) |               3 | U1937       | False                 |                          0 |
| C11817     | 1868636 | 15:03   | small group (2-9 users) |               2 | U8422       | False                 |                          0 |
| C8731      | 1868640 | 15:04   | small group (2-9 users) |               2 | U7670       | False                 |                          0 |
| C1048      | 1868651 | 15:04   | small group (2-9 users) |               2 | U900        | False                 |                          0 |
| C4573      | 1868670 | 15:04   | small group (2-9 users) |               4 | U3975       | False                 |                          0 |
| C3801      | 1868682 | 15:04   | small group (2-9 users) |               3 | U3388       | False                 |                          0 |
| C4674      | 1868684 | 15:04   | small group (2-9 users) |               2 | U4050       | False                 |                          1 |
| C13175     | 1868699 | 15:04   | small group (2-9 users) |               3 | U3172       | False                 |                          0 |
| C9449      | 1868702 | 15:05   | small group (2-9 users) |               2 | U8168       | False                 |                          0 |
| C14232     | 1868747 | 15:05   | small group (2-9 users) |               4 | U3588       | True                  |                          0 |
| C4930      | 1868753 | 15:05   | shared (10-99 users)    |              10 | U9287       | False                 |                          9 |
| C11571     | 1868768 | 15:06   | small group (2-9 users) |               2 | U6518       | False                 |                          0 |
| C14272     | 1868772 | 15:06   | small group (2-9 users) |               2 | U3584       | True                  |                          0 |
| C14154     | 1868778 | 15:06   | small group (2-9 users) |               2 | U936        | False                 |                          0 |
| C12529     | 1868794 | 15:06   | small group (2-9 users) |               2 | U7005       | False                 |                          0 |
| C12682     | 1868794 | 15:06   | small group (2-9 users) |               2 | U2745       | False                 |                          0 |
| C3040      | 1868806 | 15:06   | small group (2-9 users) |               3 | U2745       | False                 |                          0 |
| C14311     | 1868807 | 15:06   | small group (2-9 users) |               2 | U5648       | True                  |                          0 |
| C7334      | 1868811 | 15:06   | small group (2-9 users) |               2 | U5188       | False                 |                          0 |
| C6683      | 1868814 | 15:06   | small group (2-9 users) |               2 | U5844       | False                 |                          0 |
| C14313     | 1868831 | 15:07   | single-user             |               1 | U4075       | True                  |                          0 |
| C8510      | 1868831 | 15:07   | small group (2-9 users) |               3 | U7481       | False                 |                          0 |
| C12778     | 1868848 | 15:07   | small group (2-9 users) |               5 | U4075       | False                 |                          0 |
| C14263     | 1868881 | 15:08   | small group (2-9 users) |               3 | U9830       | True                  |                          0 |
| C14315     | 1868907 | 15:08   | small group (2-9 users) |               2 | U5648       | True                  |                          0 |
| C11773     | 1868934 | 15:08   | small group (2-9 users) |               2 | U5854       | False                 |                          0 |
| C12176     | 1868935 | 15:08   | small group (2-9 users) |               2 | U2444       | False                 |                          0 |

…4 more rows

## Peer accounts (overlap on non-hub computers)
Accounts that share many of the same machines may be the same team/tool (e.g. another admin account).

| user   |   shared_computers |   their_total_computers |
|:-------|-------------------:|------------------------:|
| U1937  |                 12 |                      61 |
| U8060  |                 12 |                     178 |
| U7966  |                 11 |                     134 |
| U2338  |                 10 |                      57 |
| U1588  |                  9 |                      35 |
| U3011  |                  9 |                      66 |
| U4957  |                  9 |                      37 |
| U125   |                  8 |                      47 |

![U4075](deepdive_U4075.png)