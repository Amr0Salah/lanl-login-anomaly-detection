# Deep-dive: U5204

## Profile
- Events: 5,641; distinct computers: 161; active days: 28 of 28
- First seen t=26080 (day 0), last seen t=2417894 (day 27)
- Computers by type: small group (2-9 users): 112, shared (10-99 users): 26, single-user: 13, hub/server (>=100 users): 10
- Events per computer: median 2, max 2,326 (C5954); computers touched only once: 68
- Computers where U5204 is NOT the main user: 145 of 161 (90%); distinct 'owners' of those machines: 81

## Daily timeline

|   day |   events |   computers |   new_computers |   first_hour |   last_hour |
|------:|---------:|------------:|----------------:|-------------:|------------:|
|     0 |      202 |          10 |              10 |            7 |          23 |
|     1 |      115 |           3 |               1 |            0 |          23 |
|     2 |      274 |          15 |               7 |            0 |          23 |
|     3 |      261 |          11 |               0 |            0 |          23 |
|     4 |      173 |           7 |               0 |            0 |          23 |
|     5 |       64 |           3 |               0 |            0 |          23 |
|     6 |      133 |          10 |               0 |            0 |          23 |
|     7 |      114 |           3 |               0 |            0 |          23 |
|     8 |      264 |          11 |               1 |            0 |          23 |
|     9 |      403 |           7 |               0 |            0 |          23 |
|    10 |      222 |          10 |               2 |            0 |          23 |
|    11 |      123 |           3 |               0 |            0 |          23 |
|    12 |      118 |           3 |               0 |            0 |          23 |
|    13 |      102 |           8 |               0 |            0 |          23 |
|    14 |      438 |          11 |               1 |            1 |          23 |
|    15 |      718 |          70 |              57 |            0 |          23 |
|    16 |      379 |          83 |              67 |            0 |          23 |
|    17 |       31 |           3 |               1 |            1 |          22 |
|    18 |       67 |          10 |               2 |            0 |          22 |
|    19 |       65 |           2 |               0 |            0 |          23 |
|    20 |       60 |           9 |               0 |            0 |          23 |
|    21 |      361 |          13 |               1 |            0 |          23 |
|    22 |      151 |          12 |               2 |            0 |          22 |
|    23 |      413 |          15 |               3 |            0 |          23 |
|    24 |      156 |          14 |               6 |            1 |          23 |
|    25 |       80 |           3 |               0 |            0 |          23 |
|    26 |       65 |           2 |               0 |            1 |          22 |
|    27 |       89 |           9 |               0 |            0 |          23 |

## Time-of-day profile
- Top hours: 16h:562, 15h:502, 14h:435, 9h:406, 7h:387
- Share of events in quiet hours (23–05): 16.3%
- Most common second-of-day values (repeat across days ⇒ scheduled job): 01:01:02 ×12, 16:21:44 ×12, 16:19:56 ×11, 16:21:43 ×11, 01:01:01 ×10
- Most common gaps between events (s): 1s ×2171, 2s ×162, 3s ×67, 4s ×66, 7s ×36

## Burst anatomy — day 16 (67 never-before-seen computers)
- New computers reached between 5h and 10h (355 min span); median gap between new hosts: 16s
- Type of newly reached hosts: small group (2-9 users): 49, shared (10-99 users): 10, single-user: 8
- Hosts that were themselves brand-new to the whole network that day: 8
- Hosts never touched again by U5204 after the burst: 64

| computer   |       t | hh:mm   | type                    |   users_on_host | main_user   | host_new_to_network   |   U5204_events_on_it_later |
|:-----------|--------:|:--------|:------------------------|----------------:|:------------|:----------------------|---------------------------:|
| C10051     | 1400603 | 05:03   | small group (2-9 users) |               3 | U8526       | False                 |                          4 |
| C4779      | 1400770 | 05:06   | shared (10-99 users)    |              43 | U7116       | False                 |                          0 |
| C1793      | 1400800 | 05:06   | shared (10-99 users)    |              11 | U4381       | False                 |                          0 |
| C10037     | 1400903 | 05:08   | small group (2-9 users) |               3 | U4258       | False                 |                          0 |
| C10023     | 1400906 | 05:08   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C10029     | 1400937 | 05:08   | small group (2-9 users) |               5 | U4258       | False                 |                          0 |
| C13740     | 1400946 | 05:09   | single-user             |               1 | U5204       | True                  |                          0 |
| C10049     | 1400952 | 05:09   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C10048     | 1400976 | 05:09   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C10041     | 1401062 | 05:11   | small group (2-9 users) |               3 | U4258       | False                 |                          0 |
| C7325      | 1401093 | 05:11   | small group (2-9 users) |               3 | U6392       | False                 |                          0 |
| C10030     | 1401132 | 05:12   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C11553     | 1401142 | 05:12   | small group (2-9 users) |               2 | U264        | False                 |                          0 |
| C13538     | 1401162 | 05:12   | small group (2-9 users) |               4 | U6637       | False                 |                          0 |
| C13741     | 1401173 | 05:12   | single-user             |               1 | U5204       | True                  |                          0 |
| C10042     | 1401193 | 05:13   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C13742     | 1401201 | 05:13   | single-user             |               1 | U5204       | True                  |                          0 |
| C13743     | 1401205 | 05:13   | single-user             |               1 | U5204       | True                  |                          0 |
| C11942     | 1401216 | 05:13   | small group (2-9 users) |               2 | U3767       | False                 |                          0 |
| C10043     | 1401226 | 05:13   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C11111     | 1401228 | 05:13   | small group (2-9 users) |               3 | U8782       | False                 |                          0 |
| C13744     | 1401261 | 05:14   | single-user             |               1 | U5204       | True                  |                          0 |
| C1972      | 1401275 | 05:14   | small group (2-9 users) |               4 | U1788       | False                 |                          0 |
| C10044     | 1401288 | 05:14   | small group (2-9 users) |               4 | U9692       | False                 |                          0 |
| C10506     | 1401296 | 05:14   | shared (10-99 users)    |              13 | U1755       | False                 |                          0 |
| C13745     | 1401337 | 05:15   | single-user             |               1 | U5204       | True                  |                          0 |
| C9552      | 1401339 | 05:15   | small group (2-9 users) |               3 | U4258       | False                 |                          0 |
| C3816      | 1401379 | 05:16   | shared (10-99 users)    |              43 | U7563       | False                 |                          0 |
| C13746     | 1401387 | 05:16   | single-user             |               1 | U5204       | True                  |                          0 |
| C5789      | 1401398 | 05:16   | small group (2-9 users) |               3 | U5049       | False                 |                          0 |
| C9877      | 1401420 | 05:17   | small group (2-9 users) |               4 | U4258       | False                 |                          0 |
| C10032     | 1401420 | 05:17   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C4706      | 1401459 | 05:17   | shared (10-99 users)    |              21 | U4091       | False                 |                          0 |
| C6727      | 1401528 | 05:18   | small group (2-9 users) |               4 | U6265       | False                 |                          0 |
| C10045     | 1401837 | 05:23   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C7084      | 1402364 | 05:32   | shared (10-99 users)    |              27 | U8911       | False                 |                          0 |
| C13748     | 1406357 | 06:39   | single-user             |               1 | U5204       | True                  |                          0 |
| C10050     | 1406364 | 06:39   | small group (2-9 users) |               2 | U4258       | False                 |                          0 |
| C9490      | 1406401 | 06:40   | shared (10-99 users)    |              20 | U3139       | False                 |                          0 |
| C1994      | 1406411 | 06:40   | small group (2-9 users) |               4 | U1808       | False                 |                          0 |

…27 more rows

## Peer accounts (overlap on non-hub computers)
Accounts that share many of the same machines may be the same team/tool (e.g. another admin account).

| user   |   shared_computers |   their_total_computers |
|:-------|-------------------:|------------------------:|
| U4258  |                107 |                     182 |
| U3694  |                 25 |                      44 |
| U8670  |                 12 |                      33 |
| U2217  |                 11 |                      30 |
| U3342  |                 10 |                      29 |
| U7926  |                 10 |                      32 |
| U7860  |                  8 |                      25 |
| U8782  |                  8 |                      26 |

![U5204](deepdive_U5204.png)