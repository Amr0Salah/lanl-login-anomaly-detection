# Deep-dive: U8060

## Profile
- Events: 27,791; distinct computers: 178; active days: 24 of 28
- First seen t=40647 (day 0), last seen t=2411426 (day 27)
- Computers by type: small group (2-9 users): 150, single-user: 20, shared (10-99 users): 8
- Events per computer: median 19, max 7,016 (C137); computers touched only once: 41
- Computers where U8060 is NOT the main user: 138 of 178 (78%); distinct 'owners' of those machines: 135

## Daily timeline

|   day |   events |   computers |   new_computers |   first_hour |   last_hour |
|------:|---------:|------------:|----------------:|-------------:|------------:|
|     0 |      145 |           6 |               6 |           11 |          11 |
|     1 |     2552 |          11 |               7 |            7 |          23 |
|     2 |      550 |           6 |               1 |            0 |          16 |
|     3 |      379 |          14 |               9 |            8 |          15 |
|     4 |      536 |           6 |               4 |            0 |          23 |
|     5 |       99 |           5 |               0 |            0 |           3 |
|     7 |        6 |           2 |               1 |           20 |          20 |
|     8 |       95 |           5 |               2 |            7 |           9 |
|     9 |       63 |           4 |               1 |           11 |          11 |
|    11 |     5452 |          81 |              71 |           11 |          23 |
|    12 |       12 |           3 |               1 |            4 |           4 |
|    14 |      253 |          10 |               6 |            7 |          16 |
|    15 |     1521 |          13 |               8 |            4 |          23 |
|    16 |      999 |          10 |               3 |            0 |          22 |
|    17 |      491 |           6 |               1 |            0 |          23 |
|    18 |      436 |           7 |               2 |            0 |          13 |
|    19 |        2 |           2 |               0 |            4 |           4 |
|    21 |      260 |           8 |               3 |            6 |          21 |
|    22 |    11050 |          55 |              44 |            0 |          23 |
|    23 |      624 |          10 |               3 |            0 |          23 |
|    24 |      928 |          10 |               4 |            3 |          23 |
|    25 |      730 |           8 |               0 |            0 |          21 |
|    26 |      359 |           5 |               0 |            3 |          23 |
|    27 |      249 |           6 |               1 |            1 |          21 |

## Time-of-day profile
- Top hours: 14h:5800, 13h:4562, 15h:4276, 11h:1568, 9h:1544
- Share of events in quiet hours (23–05): 8.9%
- Most common second-of-day values (repeated times could come from a scheduled job): 14:00:50 ×14, 15:01:56 ×13, 15:17:55 ×13, 15:15:58 ×12, 15:16:06 ×12
- Most common gaps between events (s): 1s ×6230, 2s ×1434, 3s ×546, 4s ×372, 5s ×287

## Burst anatomy — day 11 (71 never-before-seen computers)
- New computers reached between 11h and 14h (189 min span); median gap between new hosts: 60s
- Type of newly reached hosts: small group (2-9 users): 63, single-user: 7, shared (10-99 users): 1
- Hosts that were themselves brand-new to the whole network that day: 8
- Hosts never touched again by U8060 after the burst: 70

| computer   |      t | hh:mm   | type                    |   users_on_host | main_user   | host_new_to_network   |   U8060_events_on_it_later |
|:-----------|-------:|:--------|:------------------------|----------------:|:------------|:----------------------|---------------------------:|
| C1005      | 990194 | 11:03   | small group (2-9 users) |               3 | U857        | False                 |                          0 |
| C10352     | 990227 | 11:03   | small group (2-9 users) |               4 | U5382       | False                 |                          0 |
| C9719      | 990359 | 11:05   | shared (10-99 users)    |              10 | U8060       | False                 |                          0 |
| C674       | 990626 | 11:10   | small group (2-9 users) |               2 | U539        | False                 |                          0 |
| C6092      | 991232 | 11:20   | small group (2-9 users) |               2 | U2799       | False                 |                          0 |
| C12611     | 991421 | 11:23   | small group (2-9 users) |               3 | U7110       | False                 |                          0 |
| C6531      | 991664 | 11:27   | small group (2-9 users) |               2 | U5698       | False                 |                          0 |
| C12991     | 991897 | 11:31   | small group (2-9 users) |               2 | U1206       | False                 |                          0 |
| C2646      | 993847 | 12:04   | small group (2-9 users) |               2 | U2391       | False                 |                          0 |
| C9440      | 993932 | 12:05   | small group (2-9 users) |               5 | U2468       | False                 |                          0 |
| C13235     | 994573 | 12:16   | single-user             |               1 | U8060       | True                  |                          0 |
| C9790      | 994817 | 12:20   | small group (2-9 users) |               2 | U4075       | False                 |                          0 |
| C1107      | 996022 | 12:40   | small group (2-9 users) |               2 | U950        | False                 |                          0 |
| C1201      | 996250 | 12:44   | small group (2-9 users) |               2 | U1045       | False                 |                        398 |
| C4630      | 996313 | 12:45   | small group (2-9 users) |               2 | U4014       | False                 |                          0 |
| C1657      | 996345 | 12:45   | small group (2-9 users) |               2 | U1494       | False                 |                          0 |
| C3134      | 996352 | 12:45   | small group (2-9 users) |               2 | U2827       | False                 |                          0 |
| C6938      | 996398 | 12:46   | small group (2-9 users) |               3 | U6047       | False                 |                          0 |
| C2014      | 996398 | 12:46   | small group (2-9 users) |               2 | U1829       | False                 |                          0 |
| C3945      | 996483 | 12:48   | small group (2-9 users) |               2 | U3503       | False                 |                          0 |
| C5526      | 996545 | 12:49   | small group (2-9 users) |               2 | U4815       | False                 |                          0 |
| C13243     | 996640 | 12:50   | single-user             |               1 | U8060       | True                  |                          0 |
| C13248     | 997400 | 13:03   | single-user             |               1 | U8060       | True                  |                          0 |
| C2678      | 997760 | 13:09   | small group (2-9 users) |               2 | U2420       | False                 |                          0 |
| C11470     | 997810 | 13:10   | small group (2-9 users) |               2 | U9118       | False                 |                          0 |
| C8005      | 997852 | 13:10   | small group (2-9 users) |               2 | U2870       | False                 |                          0 |
| C7907      | 998131 | 13:15   | small group (2-9 users) |               2 | U6931       | False                 |                          0 |
| C7728      | 998346 | 13:19   | small group (2-9 users) |               2 | U6764       | False                 |                          0 |
| C8916      | 998838 | 13:27   | small group (2-9 users) |               6 | U7843       | False                 |                          0 |
| C7958      | 998838 | 13:27   | small group (2-9 users) |               2 | U6975       | False                 |                          0 |
| C9351      | 998840 | 13:27   | small group (2-9 users) |               4 | U720        | False                 |                          0 |
| C13259     | 998873 | 13:27   | small group (2-9 users) |               3 | U5460       | True                  |                          0 |
| C2738      | 998930 | 13:28   | small group (2-9 users) |               2 | U2477       | False                 |                          0 |
| C10998     | 998970 | 13:29   | small group (2-9 users) |               3 | U8947       | False                 |                          0 |
| C3971      | 998973 | 13:29   | small group (2-9 users) |               2 | U1919       | False                 |                          0 |
| C13260     | 998982 | 13:29   | single-user             |               1 | U8060       | True                  |                          0 |
| C1399      | 999113 | 13:31   | small group (2-9 users) |               2 | U1242       | False                 |                          0 |
| C11186     | 999171 | 13:32   | small group (2-9 users) |               4 | U1342       | False                 |                          0 |
| C2934      | 999181 | 13:33   | small group (2-9 users) |               4 | U2652       | False                 |                          0 |
| C7272      | 999395 | 13:36   | small group (2-9 users) |               2 | U6340       | False                 |                          0 |

…31 more rows

## Peer accounts (overlap on non-hub computers)
Accounts that share many of the same machines could be related, but this does not confirm it.

| user   |   shared_computers |   their_total_computers |
|:-------|-------------------:|------------------------:|
| U4075  |                 12 |                     626 |
| U1937  |                  6 |                      61 |
| U3091  |                  6 |                      63 |
| U3011  |                  5 |                      66 |
| U3270  |                  5 |                      15 |
| U3846  |                  5 |                      47 |
| U7966  |                  5 |                     134 |
| U1226  |                  4 |                      15 |

![U8060](deepdive_U8060.png)