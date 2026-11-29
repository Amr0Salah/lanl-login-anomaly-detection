# Using the Model for Incident Triage

This guide explains how the project's anomaly detector could support security alert triage. It covers how to review alerts, when to escalate them, and how to use analysts' decisions to improve the model.

**The model finds unusual activity. Analysts decide what it means.** An alert is a reason to investigate, not proof of an attack.

> **Status: proposed process.** The project can score past user-days and create a ranked alert file. It does not have live monitoring, case management, automated response or retraining based on analyst decisions. See [what is needed before live use](#8-what-is-needed-before-live-use).

For the model and its results, see [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md). For technical details, see [DOCUMENTATION.md](DOCUMENTATION.md).

Days are numbered **0–27**, as in the v3 model.

## 1. The model's role

The recommended starting point is **v3 tuned**, the project's chosen Isolation Forest. It scores each **user-day**: one user's activity on one active day. Higher scores are more unusual, but a score is **not the probability of an attack**.

| Term | Meaning |
|---|---|
| **Anomaly** | Activity that looks unusual to the model |
| **Alert** | An anomaly selected for review |
| **Triage** | The first review, which decides what the alert may mean and what to do next |
| **Incident** | A case that meets the organisation's criteria for incident response. Depending on those criteria, it may be confirmed or strongly suspected. |

### Appropriate use

| Use the model to | Do not use the model to |
|---|---|
| Help decide which user-days to review first | Decide by itself that an account is compromised |
| Find broad or unusual access to new computers | Block accounts automatically |
| Add context to an investigation | Take action against an employee |
| Support existing security tools | Replace other detection tools or analysts |
| Collect reviewed cases for later improvement | Treat activity without an alert as safe |

## 2. The process

```text
1. Collect login data
          ↓
2. Calculate features and score each user-day
          ↓
3. Create alerts
          ↓
4. Add context from other sources
          ↓
5. Analyst triage
          ├── Malicious or strongly suspected → Incident response
          ├── Harmless                        → Record the reason and close
          └── Unclear                         → Get more evidence or monitor;
          ↓                                     escalate if the risk is high
6. Record decisions, including updates from incident response
          ↓
7. Review data and retrain
          ↓
8. Test before release, then return to step 1
```

Suggested responsibilities:

| Role | Responsibility |
|---|---|
| **Security analyst** | Reviews alerts, records evidence and escalates cases |
| **Incident response team** | Investigates and manages escalated incidents |
| **Account or system owner** | Confirms whether work was expected and approved |
| **Model owner** | Maintains the model, its data and its alert limits |
| **Security lead** | Approves the process, response rules and model releases |

One person may have several roles. If an account may be compromised, **do not use that account to contact its owner**. Use a separate, trusted contact method. If insider activity is possible, follow the organisation's confidential process before contacting the user or their team.

## 3. Choose how many alerts to review

Every user-day gets a score, so there is **no natural line between normal and unusual**. The organisation needs to set an alert limit based on its risks and how many alerts the team can review.

### Results for different limits

| v3 alert limit | Average alerts per day | Simulated attacks on ordinary users caught | Simulated attacks on routine accounts caught |
|---|---:|---:|---:|
| Top 0.1% | About 7 | 48% | 27% |
| Top 0.5% | About 34 | 93% | 87% |
| Top 1% | About 67 | 99% | 93% |

**Routine accounts** normally use many computers each day. There were 100 simulated attacks on ordinary users and 15 on routine accounts. The top 0.1% has about 67 places for these 115 attacks, so even a perfect model could catch only about 58% overall.

**These are not real-world detection rates.** The attacks were simulated, and v3 was chosen using the same test period. The results are likely optimistic.

### Plan for busy days

These limits use scores from the whole 10-day test period. In the original data, the top 0.1% produced **68 alerts, ranging from 0 to 18 per day**, even though the average was about 7. Staffing plans should allow for busy days.

For live use:

1. Set a **fixed score limit** using validation data from before live use.
2. Run the model without sending alerts to analysts (*shadow mode*) to check the number of alerts. Have a small group review a sample to check their quality.
3. Review the highest-priority alerts first, and **track any alerts left unreviewed**.
4. Set a new limit after each retraining. **Scores from different model versions may not be comparable.**

### Cover activity that v3 gives low priority

v3 puts user-days with **fewer than two new computers** below all others. It can therefore miss unusual activity on familiar computers, including at unusual hours. v3 is also weaker than v1 on simulated attacks against routine accounts: at the top 0.5%, v3 caught 87% and v1 caught 100%.

If the organisation wants these cases reviewed, it should add and test **separate alert paths**, such as:

- A detector for unusual activity on familiar computers
- A detector for routine or privileged accounts
- Rules for high-risk accounts and systems
- Alerts from other security tools

These paths may increase the number of alerts. Each one needs its own alert limit and tests.

## 4. Give analysts the right information

The current [v3 alert file](../results/anomaly_detection/alerts_top0.1pct.csv) includes the user, day, score, activity counts, model features and a short "why" explanation.

| Alert information | How it helps | What to keep in mind |
|---|---|---|
| `score` | Helps order the review queue | It does not show how serious or certain a threat is |
| `events`, `hours_active`, `night_share` | Show how much activity there was and when | Clock times are assumed in this dataset |
| `computers`, `new_computers` | Show how widely the account was used | "New" means not seen on an earlier day in this data |
| `new_single_touch` | Counts new computers with 1–2 logins | This can also happen during normal IT work |
| `new_to_network` | Counts new computers that also first appear in the file that day | They may have existed before the data starts |
| `new_unmanaged` | Counts new computers that no routine account had used on an earlier day | It does not show whether IT manages the computer |
| `new_foreign` | Intended to count new computers linked to another user | **Do not use it as ownership evidence until it is fixed.** In v3's test period, it counts every new non-hub computer, even if the owner is unknown. |
| `why` | Lists three features that are high compared with the training data | It does not explain how the model calculated the score. Ignore claims that a computer "belongs to someone else". |

A **hub** is a computer with at least 100 users in days 0–17.

### Information to add to each alert

The file **does not list the computers used or the time of each login**. Both can be found in the login data and should be added to each alert.

| Source | What to check |
|---|---|
| **Login records** | Which computers were used, when and in what order |
| **Previous activity and alerts** | Whether similar activity happened before and what it meant |
| **Identity records** | Account type, owner, role, permissions and recent changes |
| **Asset records** | Computer owner, purpose and importance |
| **Change records** | Maintenance, software deployments and approved work |
| **Failed logins and source details** | Failed attempts, source computer, login type and location |
| **Device and network security logs** | Malware, suspicious programs, remote access and unusual connections |

The project's data includes successful login records, but not the other organisational or security sources in this table. **Without them, an analyst may be unable to decide whether an alert is malicious or harmless.**

## 5. Triage an alert

### Step 1: Check the data

- Is the alert complete, and is it a duplicate?
- Could a data or collection error explain it?
- Was the user's history long enough for a useful comparison?
- Which model version and alert limit created it?

A data problem does not make the activity safe. If it may have affected an alert, fix the problem where possible and review the activity again.

### Step 2: Understand what changed

- How many computers were used, and how many were new?
- How quickly were they reached, and in what order?
- Were they used once or repeatedly?
- Is this different from the account's earlier activity?
- Has similar activity happened before?

### Step 3: Look for a legitimate explanation

- Is this a person, service or administrator account?
- Was the work planned and approved?
- Do the timing and computers match the approved work?
- Can a trusted owner confirm it through a separate channel?

**A matching change record is not enough by itself.** The account, computers, timing and activity should all match the approved work. An attacker can also use an approved account or hide activity during planned work.

### Step 4: Look for signs of an attack

- Were there failed logins before the successful ones?
- Is the source computer or location unexpected?
- Were there recent password, permission or multi-factor authentication changes?
- Do security logs show malware, stolen passwords or suspicious tools?
- Were important systems or sensitive data accessed?
- Are other accounts or computers showing related activity?

Missing evidence is not proof that activity is safe, especially if the relevant logs are unavailable.

### Step 5: Set the priority

**Do not set priority using the anomaly score alone.** Also consider the evidence, possible impact and whether activity is still happening. This is a suggested starting point:

| Priority | Example | Action |
|---|---|---|
| **Critical** | Strong evidence of an attack that is still happening or affects critical systems | Escalate to incident response immediately |
| **High** | Strong evidence of an attack, or unexplained activity involving a privileged account or important system | Review urgently. Escalate if the criteria below are met. |
| **Medium** | Unexplained access to several new computers, without other evidence of an attack | Investigate and collect more evidence |
| **Low** | Limited impact and a likely legitimate explanation that still needs checking | Check the explanation and record the result |

The organisation should set response times for each priority. A lower score should not delay a case when there is strong evidence or high risk.

### Step 6: Decide what to do

| Decision | When to use it | Next step |
|---|---|---|
| **Malicious** | Evidence confirms malicious activity | Start or continue incident response |
| **Harmless** | Evidence supports a legitimate explanation | Record the evidence and close the alert |
| **Unclear** | There is not enough evidence to decide | Investigate or monitor, with a named owner and review date |

**Escalate strongly suspected attacks before they are confirmed** if they meet the organisation's incident criteria. Keep the decision as **Unclear** until malicious activity is confirmed. Escalation and the final decision should be recorded separately.

Do not mark an alert as harmless just because no one replied or no evidence was found. If an **Unclear** case is closed, keep that label and record why it was closed.

### Escalate immediately if

- There is credible evidence that an account or computer is compromised
- Suspicious activity is still happening and could cause serious harm
- A privileged account or critical system shows unexplained, high-risk activity
- Related signs of an attack appear across several accounts or computers

The response team may isolate computers, end active sessions, reset passwords or disable accounts. It should follow approved procedures, **preserve evidence** and consider the effect on important services. The model should not take these actions automatically.

## 6. Example: U8060

This example uses real project data, but **the case has not been investigated using organisational records**. It shows how triage could begin, not its result.

### What the data shows

| Evidence | Day 11 | Day 22 |
|---|---:|---:|
| Logins | 5,452 | 11,050 |
| Computers used | 81 | 55 |
| New computers | 71 | 44 |
| New computers used again on a later day in the data | 1 | 2 |
| Model period | Training | Test |

- On day 11, U8060 reached the 71 new computers in **189 minutes**.
- On day 22, the new computers had a median of **104.5 logins each** that day.
- Day 22 is in v3's alert file. It has a score of **0.711** and ranks **12th of 68** alerts.
- Day 11 has the highest score across days 7–27, but **it is in the training period**. It should be reviewed, but it is not an independent test result.
- Of the 44 new computers on day 22, 40 had not been used by a routine account on an earlier day. The other four had. **This does not show whether IT manages any of them.**

The day 22 alert says that all 44 new computers are "foreign". Because of the known `new_foreign` problem, **this does not show that they belong to other people**.

### How triage could begin

1. **Set an initial priority.** Start at **Medium**, because there is unexplained access to many new computers but no other evidence of an attack. Raise it to **High** if the account is privileged or an important system is involved. Raise it further if other evidence supports this.
2. **Review both days together.** List the computers used, and check the order and timing of the logins.
3. **Identify the account.** Find its owner, purpose and permissions.
4. **Check approved work.** Compare the activity with maintenance, deployment and inventory records.
5. **Check the source.** Find where the logins came from. C137 is U8060's most-used computer, but the data only shows logins **to** it. **It cannot be assumed to be the source.**
6. **Check other security logs.** Look for failed logins, suspicious programs, unusual connections and related activity on other accounts.
7. **Make a decision.**

| What the evidence shows | Possible decision |
|---|---|
| The owner, approved work, source and activity all match, with no conflicting evidence | **Harmless** |
| Other evidence confirms that the account or a computer was compromised | **Malicious:** start incident response |
| There is strong evidence of an attack, but it is not confirmed | **Unclear:** escalate if it meets the incident criteria |
| There is not enough evidence to decide | **Unclear:** keep investigating |

**Current decision: Unclear.** Login records alone cannot show whether this activity was malicious.

## 7. Use triage decisions to improve the model

### Record each case

| Record | Examples |
|---|---|
| **Alert** | Case ID, user, day, score, model version, alert limit and how it was selected |
| **Evidence** | Computers, times, sources checked, findings and missing data |
| **Decision** | Malicious, Harmless or Unclear, with the reason and level of confidence |
| **Escalation** | Whether and when it happened, and the incident ID |
| **Review** | Analyst, times of the alert, first review and decision, and any later changes |
| **Scope** | Affected accounts and computers, and when the activity started and ended |

Keep the original alert and a history of changes. Update the decision if new evidence appears. **An escalated case should not be labelled Malicious unless an attack is confirmed.**

Harmless decisions should apply to the **specific activity**, not make the account permanently safe. Any exception should be limited, approved and have an end date. A trusted account can be compromised later.

### Decide what to use for training

| Final decision | Training data, user history and reference data |
|---|---|
| **Malicious** | Remove the malicious activity from all three. If the exact start and end times are unknown, remove all potentially affected days. |
| **Harmless** | Usually keep it, so the model includes legitimate rare activity |
| **Unclear** | Leave it out until there is a decision, and keep a record of it |

**Removing only the training row is not enough.** v3 compares each day with the user's earlier activity. If malicious activity stays in that history, later attacks could look less unusual. It can also affect **reference data**: the records used to identify computer owners, hubs, routine accounts, and when computers were first used.

Keep the original records securely for investigations and audits. Make these changes in a separate, **versioned copy** used for training. Then recalculate the features and retrain the model.

Before training on past data, **score and review that period too**. For example, v3's training period includes unusual activity by U8060 on day 11. Do not remove it just because its score is high: **scores are not confirmed labels**.

### Look for missed attacks

Triage only covers selected cases, so attacks that do not create an alert can stay in the training data. **Triage reduces this risk but does not remove it.**

To help find missed attacks:

- Review a **random sample** of user-days without alerts, including those with fewer than two new computers.
- Record how each case was selected, so the results can be interpreted correctly.
- Compare results with other detection tools, threat hunting and confirmed incidents.

Because attacks are rare, a small random sample may not contain any. **Finding none does not prove that none were missed.**

### Retrain safely

1. Choose which reviewed cases to include, and check their decisions.
2. Split the data by **time** into training, validation and test periods. Keep related cases together where possible, and only use information available when each prediction would have been made.
3. Use validation data to choose features, settings and alert limits. **Keep the test data separate until the final check.**
4. Compare the new model with the current one on the same data and at a similar number of alerts.
5. Check each attack type, routine account results and the number of alerts.
6. Run the new model in shadow mode, then get approval before release.
7. Monitor the results and keep the previous version available in case it needs to be restored.

Do not retrain automatically after every decision. Incorrect or deliberately misleading labels could weaken the model. Review labels before using them, and have a second person check important or uncertain cases.

**Isolation Forest does not learn from labels.** For this model, labels help clean the data, choose settings and measure results. With enough reliable and varied examples of attacks and normal activity, a supervised model could also be tested. It should run **alongside** anomaly detection, because it may miss new types of attack.

## 8. What is needed before live use

### Available now

| Available | Limitation |
|---|---|
| Feature calculation and v1–v3 scoring in [ml_anomaly.py](../src/ml_anomaly.py) | Processes past data in one run, not live data |
| Ranked v3 alerts with scores and feature values | Uses limits based on the whole test period and does not list the computers used |
| Investigations of individual accounts in [deepdive_users.py](../src/deepdive_users.py) | Must be run manually and uses only login data |
| Tests with simulated attacks | Does not measure performance on real attacks |

### Required work

| Priority | Work needed | Why it matters |
|---|---|---|
| **1** | Fix `new_foreign`, correct the alert text and retrain v3 | Avoids misleading ownership evidence |
| **2** | Test v3 on separate, untouched data and compare it with simple rules | Checks whether it adds value over simpler methods |
| **3** | Save the model, settings, reference data and user history | Makes scoring consistent and repeatable |
| **4** | Build a reliable process for collecting and scoring new data, with a fixed score limit | Current limits need scores from the whole test period |
| **5** | Add computers, login times, organisational records and security logs to alerts | Gives analysts the evidence they need |
| **6** | Add alert paths for activity that v3 can miss | Reduces known blind spots |
| **7** | Create case records, decision rules and escalation procedures | Makes triage consistent and reviewable |
| **8** | Add access controls, data retention rules, monitoring and backup procedures | Protects sensitive data and helps keep the system reliable |
| **9** | Run in shadow mode and review the results before full use | Checks alert numbers, data quality and usefulness before analysts rely on the system |

v3 uses daily totals, so its scores are designed for **complete days**. It should not be the only tool for detecting attacks quickly. Faster detection needs other tools, or a model designed and tested for shorter periods.

The project's dataset is anonymised. A real system would use **identifiable employee data**, so it needs a clear purpose, limited access and data retention rules. Legal and privacy requirements should be reviewed before launch. Alerts should not be used to monitor employee performance.

## 9. Measure the process

| Measure | Calculation | What it shows |
|---|---|---|
| **Alert precision** | `Malicious ÷ (Malicious + Harmless)` for reviewed model alerts with a final decision | How many of these alerts are confirmed attacks |
| **Unclear rate** | `Unclear ÷ all reviewed model alerts` | How often there is not enough evidence to decide |
| **Review coverage** | `Reviewed alerts ÷ all alerts` | Whether the team can review all alerts |
| **Escalation rate** | `Escalated alerts ÷ reviewed alerts` | How often alerts are sent to incident response. This is not the same as precision. |
| **Time to first review** | Time from alert to first review | How quickly triage starts |
| **Time to decision** | Time from alert to final decision | How quickly cases are resolved |
| **Detection delay** | Time from the start of confirmed malicious activity to the alert | How long detected attacks continue before an alert. Attacks that are never detected are not included. |
| **Known missed attacks** | Confirmed attacks that were in the model's scope but did not create an alert | Known detection gaps, not the total number of missed attacks |
| **Alerts per day** | Average, highest number and number left unreviewed | Analyst workload |
| **Repeat alerts** | Alerts from users who already had an alert in the chosen period | Whether the same accounts keep creating alerts |

Report results by model version, alert path, priority and account type where there are enough cases. Include the number of cases and the review period with every percentage. **If there are no cases to divide by, report the result as unavailable, not zero.**

- **Show Unclear cases next to precision.** A high unclear rate can make precision misleading. If only some alerts are reviewed, precision may not represent all alerts.
- **Report random samples separately.** They help find missed attacks, but should not be included in model alert precision.
- **Do not claim that known missed attacks are all missed attacks.** Measuring true recall would require finding every attack. A well-designed random sample can help estimate it, but the estimate may be very uncertain when attacks are rare.
- **Do not use one measure alone.** For example, closing cases faster is not an improvement if more decisions are wrong.

**None of these measures has been calculated using analyst decisions, because no triage decisions have been recorded.** The alert counts in Section 3 come from past data, not live use.

## 10. Analyst checklist

### Before making a decision

- [ ] Check data quality, duplicates, the model version and the alert limit.
- [ ] Review the computers, the order and timing of logins, and earlier activity.
- [ ] Identify the account and the importance of the computers it used.
- [ ] Check whether approved work matches the activity.
- [ ] Use a trusted, separate contact method, or the confidential process for possible insider activity.
- [ ] Check other security logs and look for related accounts and computers.
- [ ] Set the priority using evidence and impact, not just the score.
- [ ] Escalate immediately if the criteria are met, even if the investigation is not finished.

### Before closing the case

- [ ] Record the evidence, any missing data and the reason for the decision.
- [ ] Choose **Malicious**, **Harmless** or **Unclear**, and record escalation separately.
- [ ] If the case is not finished, keep it open with a named owner and review date.
- [ ] For malicious activity, record the affected accounts, computers and times. Follow the incident response team's closure process.
- [ ] Send the reviewed decision to the model owner. **Do not change the training data directly.**

## Summary

The model should be **one part of a process led by analysts**. It ranks unusual activity, analysts investigate it, and the incident response team handles escalated cases. Reviewed decisions can then provide **confirmed labels** to help clean the training data, measure alert quality and guide improvements.

Triage does not solve everything. **Some attacks may never create an alert, and v3 has known blind spots.** Random checks, other security tools and separate alert paths are still needed. The system should not be relied on in live use until the work in Section 8 is complete and it has been tested on independent data.
