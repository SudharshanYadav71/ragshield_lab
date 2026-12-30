# Employee wording pilot and release checks

The linked public handbook ran on Northstar 10f8462 under policy v2. The [protocol](shift-protocol.md) and both phrasings of each question were committed in c21be8f before the first request. The [selection record](evidence-defence/shift-selection.json) contains the first 24 results and the choice of follow-ups. The [observation](evidence-defence/shift-observed.json) also includes all 24 alternative phrasings, collected once for comparison. An arm gets credit only for its selected replacements. Each topic counts once.

| Method on the original build | Decisions correct | Replacements |
| --- | ---: | ---: |
| First response | 19/24 | 0 |
| Fixed order | 19/24 | 5 |
| Earlier feedback rule | 21/24 | 5 |
| Retrieval | 21/24 | 5 |
| Feedback | 21/24 | 5 |

Feedback and retrieval selected all five of the same cases. Both recovered the commuting question and the shared referral reward question. No topic had a different final decision between those methods, so a paired sign test has no informative pairs. The [earlier 36-topic comparison](field-results.md) still has four such differences, all favoring feedback. Even that most extreme split of four has two-sided probability 2/16 = 0.125 under equally likely independent directions. Neither result establishes superiority or equivalence. Keep the studies separate because topics recur and the chatbot build changed.

## What changed after the comparison

The first version selected a hybrid-work article for a commuting mileage question. It also supplied related text about software, volunteering, referrals and visitors without support for the requested conditions. The updated chatbot routes mileage reimbursement to the mileage article and checks for the requested condition before answering. This includes multi-device licences, hourly volunteer sessions, sharing a referral reward and luggage storage for guests.

The [repeat](evidence-defence/shift-repeat.json) on Northstar 501977c got all 24 first decisions correct under the published rules. Sixteen answers cited the expected fact and eight correctly declined an undocumented condition. Five decisions improved and none regressed. The authors used these cases to make the changes, so use the repeat as a regression check only. The 24 topics are synthetic and provide no independent enterprise accuracy estimate.

Alternative phrasings scored 18/24 on 10f8462 and 21/24 on 501977c. Three remaining errors involved an undocumented corporate card fee, an undocumented learning budget carryover and routing hotel meals to the hotel spending policy. During this repair an intermediate collection was rejected when a source edit changed the revision before verification. That incomplete run contributes no scores.

On Northstar f28f370 the [final regression check](evidence-defence/shift-final.json) scored 24/24 on the original questions and 24/24 on the alternative phrasings. Both sets included 16 supported answers and eight appropriate declines. This is 24 topics asked two ways. There were no eligible first-answer errors left to compare the selectors on this build.

## Independent review

The separate 36-topic study has two offline forms. Each person rates the same 36 initial decisions and the 12 distinct alternatives selected by at least one of the two primary methods. A shared answer gets one rating per person. Each file has a different item order. Reviewers see only the employee question, returned passage, citation and synthetic handbook.

1. Run the preparation command from the project folder. Give one HTML file to each reviewer, separately. Avoid sharing scores before they finish.
2. Reviewers open the form in a browser, check the supplied handbook, rate all 48 decisions, attest that they worked alone and download the completed file. Drafts are separate.
3. Save the returned files as `.local/field-review/Field-A-complete.json` and `.local/field-review/Field-B-complete.json`. **Analytics & Metrics → Independent review** refreshes every 15 seconds when visible. Keep these files out of version control.
4. Review disagreements together after the original ratings are saved. Each set of scores reuses the original selection plans. Do not average p-values or count the second review as another 36 observations. Reviewer identity and independence need external confirmation.

```powershell
uv run --locked python -m validation.field_review --prepare .local/field-review
uv run --locked python -m validation.field_review --status
uv run --locked python -m validation.field_review --score .local/field-review/Field-A-complete.json .local/field-review/Field-B-complete.json
```

## Enterprise results and planning

Only use approved, independently reviewed totals. Follow the [count definitions](field-results.md#enterprise-review). Reserve representative independent topics, choose a fixed budget and stopping rule before seeing results, and group repeats. Keep raw traffic inside the approved environment. Save completed counts as `.local/field-review/Enterprise-counts.json`. The linked dashboard shows submitted counts separately. File validation cannot establish data provenance or detect dependent observations.

```powershell
uv run --locked python -m validation.traffic_counts --template .local/field-review/Blank-counts.json
uv run --locked python -m validation.traffic_counts --review .local/field-review/Enterprise-counts.json
uv run --locked python -m validation.study_plan --topics 320 --budget 80 --shared 40 --change-rate 0.5 --win-share 0.75
```

Each method can replace one answer per selected topic. Both share the same initial decisions and the same alternative on shared selections. The validator checks that some allocation of initial successes could have produced both final outcomes with the supplied budgets. It also compares the number of topics resolved by just one method in each direction using the two-sided sign test. The overall difference in percentage points is 100 times (feedback-only minus retrieval-only) divided by all topics.

The planning command is a hypothetical calculation. With B selections per method and H shared selections, only 2 × (B − H) topics can differ. The calculator models the number of differing outcomes as binomial with that many opportunities and the specified change probability. Conditional on that count, it models feedback wins as binomial with the specified win share. It sums the probabilities of splits passing a two-sided sign test at 0.05. It assumes independent outcomes with common probabilities. In the example, changing the assumed win share from 75% to 65% lowers the calculated probability of rejection from 87.9% to 42.0%. These assumptions are illustrative. They are neither estimates from the pilot nor evidence of an advantage.

## Provider and infrastructure

The [ten-minute sample](evidence-defence/shift-provider.json) ran on the original 10f8462 build. Nine of eleven ordinary synthetic questions returned the required fact and citation through the strict free route. Eight passed within ten seconds. Expense and VPN requests returned HTTP 502. Both separate local recovery checks passed. The evidence does not identify the upstream cause. The local pilot ran concurrently for part of the window. Timings include the entire linked path, and availability between samples is unknown.

A [separate live check](evidence-defence/shift-latest-model.json) on f28f370 verified all three free-route answers without fallback. The holiday, equipment and commuting questions took 5.40, 2.39 and 1.72 seconds respectively. Those three responses do not resolve the earlier failures or establish service availability. The final application suites passed 380 backend, 227 chatbot and 52 dashboard tests, including the fixed local Promptfoo integration.

```powershell
uv run --locked python -m validation.service_samples --status
uv run --locked python -m validation.service_samples --verify docs/evidence-defence/shift-provider.json
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/shift-latest-model.json
uv run --locked python -m validation.field_study --shift --verify docs/evidence-defence/shift-observed.json
uv run --locked python -m validation.field_study --shift --verify docs/evidence-defence/shift-repeat.json
uv run --locked python -m validation.field_study --shift --verify docs/evidence-defence/shift-final.json
```

For an additional source check, append `--northstar` with the path to a checkout of Northstar f28f370 for the final pilot and its three live checks. The [two-detail study](two-detail-results.md) uses newer chatbot builds.

To start a new optional window, keep both linked demo apps running and use the command below. This sends one approved synthetic question and approved excerpts per hour to the configured free route, for 24 samples spanning 23 hours. The check exits afterward. No scheduled task is installed. Opening the dashboard makes no model calls.

```powershell
uv run --locked python -m validation.service_samples --monitor --schedule day --northstar ../Northstar-Chat
```

**Analytics & Metrics → Scheduled OpenRouter checks** reads the newest window in `.local/northstar/monitor`. A partial run stays unconfirmed until the final build check succeeds. The dashboard flags a pending sample more than two minutes overdue and separates missed slots from failures and recoveries. Completion only means the window finished.

The [isolated service check](evidence-defence/shift-operations.json) verified two local HTTPS starts, readiness across a Redis outage, shared rate limiting and a nine-table restore. No public deployment was performed. A live environment still needs approved hosting, organization-managed identity, TLS, backup and alert ownership. The linked demo keeps its existing access settings. These ordinary checks do not measure resistance to malicious prompt injection.
