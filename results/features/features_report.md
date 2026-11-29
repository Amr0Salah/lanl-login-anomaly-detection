# LANL Authentication Data — Feature-by-Feature Analysis

Each row is one authentication event: **user U authenticated to computer C at second t**. There are only 3 raw columns, so most insight comes from how they combine.

| Column | Type | Meaning |
|---|---|---|
| `time` | integer seconds | seconds since the start of collection (real date anonymised) |
| `user` | categorical ID `U<n>` | anonymised account (people *and* service accounts) |
| `computer` | categorical ID `C<n>` | anonymised host the user authenticated **to** |

Rows: **67,054,840** · missing values: 0 · exact duplicates: 0

---
## Feature 1 — `time`

**What it is:** an integer counter of seconds. Resolution is 1 second, so several events can share the same value.
- Range: 1 → 2419200 s = **28 days** (4 weeks)
- Sorted ascending: True (rows are already in time order)
- Seconds with at least one event: 100.0%; longest run of silent seconds: 4 s
- Events per second: mean 27.7, p50=24, p90=51, p99=76, max 1,025 (at t=112928)
- Events per day: mean 2,394,815, min 499,695 (day 5), max 3,399,808 (day 24). Day 28 holds only 25 event(s) — the final second.
- Hour-of-day (offset) profile: peak hour 10 (1.9× the quietest hour 3). Activity rises at hour 7 and falls after 16 → offsets roughly match a local working day.
- Night floor: even the quietest hour carries 52% of peak volume → a large always-on machine/service component.
- 7-day cycle: offsets [5, 6] are the two quietest weekdays (~53% of the others) → likely the weekend.

![f1_time.png](f1_time.png)

---
## Feature 2 — `user`

**What it is:** an anonymised account ID. It mixes human users with service/admin accounts — the data does not label which is which, so we infer it from behaviour.
- Distinct users: **9,924**; all IDs match `U<number>`: True
- Events per user: p50=2,442, p90=10,761, p99=80,324, max 2,676,710 (U12). Mean 6,757 ≫ median → heavily skewed.
- Concentration: Gini = **0.74** (0 = equal, 1 = one user does everything). Top 10 users = 13.6% of events; top 1% = 32.4%; bottom 50% = 7.5%.
- Active days per user: p50=21, p90=28, p99=28; active all 28+ days: 26.5%; only 1 day: 198
- Distinct computers per user: p50=9, p90=19, p99=40, max 626 
- First appearance: 8,432 users (85%) are seen on day 0; after day 7 only ~16 new users/day.
- ID numbering: Spearman correlation between the ID number and first-seen time = **1.00** → IDs were assigned in order of first appearance, so the number itself carries *time* information (don't use it as a numeric feature).
- Events per active day: p50=112, p90=454, p99=3,145

![f2_user.png](f2_user.png)

---
## Feature 3 — `computer`

**What it is:** the anonymised destination host. Like users, it mixes types: personal workstations, shared lab machines, and servers (e.g. domain controllers, file servers) that almost everyone touches.
- Distinct computers: **14,822** (≈1.5 per user)
- Events per computer: p50=1,078, p90=5,573, p99=50,951, max 2,377,727 (C148); Gini **0.83**
- Distinct users per computer: p50=1, p90=4, p99=48, max 5,188 (C200)

**Computer types by number of distinct users:**

|                   |   computers |      events |   % computers |   % events |
|:------------------|------------:|------------:|--------------:|-----------:|
| 1 user (personal) |        9419 | 2.79484e+07 |          63.5 |       41.7 |
| 2–9 (small group) |        4900 | 1.49781e+07 |          33.1 |       22.3 |
| 10–99 (shared)    |         409 | 7.72676e+06 |           2.8 |       11.5 |
| 100+ (server/hub) |          94 | 1.64016e+07 |           0.6 |       24.5 |

→ The 94 hub computers are 0.6% of hosts but carry 24.5% of events.
- Active days per computer: p50=17, p90=28, p99=28
- New computers: 10,000 seen on day 0; after day 7 ~137 new hosts/day (highest-numbered IDs such as C14xxx appear late).
- ID numbering vs first-seen time: Spearman **1.00** → same as users, IDs follow order of first appearance.

![f3_computer.png](f3_computer.png)

---
## Feature 4 — the `(user, computer)` pair (relationship)

**What it is:** not a column, but the most useful unit for security — *who logs on where*. Together the pairs form a bipartite graph (users ↔ computers). Lateral movement shows up as a user gaining new edges.
- Distinct pairs (edges): **106,693** — only 0.0725% of all possible user×computer combinations, so the graph is very sparse.
- Events per pair: p50=20, p90=837, p99=11,177, max 589,273; pairs seen exactly once: 8.1%
- 'Home computer' loyalty — share of a user's events on their single most-used computer: p10=36, p50=71, p90=98 (%). 20% of users do ≥90% of their activity on one host.
- Stability: of pairs active in week 1, **67%** are still active in week 4; 31% of week-4 pairs did not exist in week 1.
- New edges per day: 42,177 on day 0 (start-up effect), then median 2,149/day after the first week → this is the 'normal' rate of new access that an anomaly detector must beat.
- Days a pair is active: p50=4, p90=19, p99=28; one-day-only pairs: 30.3% (one-off access — the population where lateral movement hides).

![f4_pairs.png](f4_pairs.png)

---
## Feature 5 — engineered per-user features (for modelling)

Three raw columns are too thin for a model, so we derive behaviour features per user. Saved to `user_features.csv`.

| feature | meaning |
|---|---|
| events / active_days / events_per_day | how much and how regularly the account is used |
| distinct_computers / computers_per_day | breadth of access |
| max_computers_one_day, burstiness | peak breadth vs normal (spikes ⇒ fan-out) |
| top_computer_share | loyalty to a home machine (low ⇒ roaming/admin) |
| night_share / weekend_share | off-hours behaviour |
| hub_share | share of traffic to servers (normal background) |
| new_computers_after_wk1 | access growth after a baseline week |
| single_event_computers | hosts touched once — reconnaissance-like |

**Distribution of each engineered feature:**

|                         |    mean |     50% |      90% |      99% |             max |
|:------------------------|--------:|--------:|---------:|---------:|----------------:|
| events                  | 6756.84 | 2441.5  | 10760.7  | 80323.9  |     2.67671e+06 |
| active_days             |   20    |   21    |    28    |    28    |    29           |
| distinct_computers      |   10.75 |    9    |    19    |    40    |   626           |
| events_per_day          |  286.3  |  112    |   453.86 |  3145.23 | 92300.3         |
| computers_per_day       |    4.05 |    3.56 |     7.45 |    11.38 |   124.71        |
| max_computers_one_day   |    7.04 |    7    |    12    |    19    |   157           |
| top_computer_share      |    0.69 |    0.71 |     0.98 |     1    |     1           |
| night_share             |    0.13 |    0.12 |     0.27 |     0.61 |     1           |
| weekend_share           |    0.1  |    0.08 |     0.24 |     0.46 |     1           |
| hub_share               |    0.26 |    0.21 |     0.5  |     1    |     1           |
| new_computers_after_wk1 |    3.97 |    3    |     9    |    22    |   373           |
| single_event_computers  |    0.87 |    0    |     2    |     5    |   192           |
| burstiness              |    1.84 |    1.75 |     2.66 |     3.79 |     6.63        |

**Strongest feature correlations (Spearman):** events↔events_per_day 0.96, computers_per_day↔max_computers_one_day 0.89, distinct_computers↔max_computers_one_day 0.85, night_share↔weekend_share 0.72, computers_per_day↔distinct_computers 0.70, distinct_computers↔new_computers_after_wk1 0.67

Highly correlated pairs are redundant — pick one of each for a model.

![f5_feature_corr.png](f5_feature_corr.png)