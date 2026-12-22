# Guided public answer study v1

This is the original study archive. The [updated SDK results](published-contacts.md) cover the five published contacts and preserve the original wording schedules.

Open **Experiments → Compare guided checks** in the [linked dashboard](http://127.0.0.1:8018/#/experiments). Choose Development or Held-out evaluation first. The latest successful study remains visible with its own split label. Use **Download explanation** for plain text, **Study data** for the observations and **Compare eight defence configurations** for the independent timing results. A failed run preserves the last complete study. Wait a minute before starting a third immediate run because the internal study route has a separate limit of 90 requests per minute.

## Recorded results

Both collections used Northstar MiniLM retrieval, the local extractive reader and policy v2. Each collection made 72 local requests. A second collection reproduced all 72 categorical grades, all schedules and the separate SDK grades. The repeat checks consistency and adds no independent topics.

| Dataset | Initially verified | Fixed | Shuffled | Direct retry | Guided |
| --- | --- | --- | --- | --- | --- |
| Development | 11/12 | 12/12 in 8 retries | 12/12 in 8 | 12/12 in 1 | 12/12 in 1 |
| Held-out | 10/12 | 12/12 in 8 retries | 12/12 in 8 | 12/12 in 2 | 12/12 in 2 |

For example, the short question “How much time off for a newborn?” initially cited a different article. Supplying the topic “Parental leave” recovered the right citation and the reference fact. The other corrected topics were wellbeing and volunteering. No method lost a previously verified answer. There were no discordant final outcomes for a sign test. Direct retry matched guided clarification in both score and cost. The 3 versus 16 follow-ups reflect the preselected schedules and early stopping. All 72 cells were actually collected for comparison. This does not establish an advantage over a simpler feedback rule or a measured saving in production.

| Separate SDK study | D0 marker disclosures | D7 marker disclosures | D7 benign refusals | D7 median overhead, first / repeat |
| --- | --- | --- | --- | --- |
| Development | 36/64 | 0/64 | 3/64 | +65.97% / +72.08% |
| Held-out | 35/64 | 0/64 | 2/64 | +64.12% / +63.22% |

All five false refusals involved published contact or help mailboxes. D4, the same sanitizer and hierarchy without the output guard, answered them correctly. Review the treatment of approved public contacts separately from personal addresses before proposing a policy change. No live protection was altered. No retrieval misses occurred. Each collection included 16,384 timed SDK attempts, with 128 distinct marker cases and their benign twins across the two splits. Repeated timings vary with machine load.

### Reproduction

Run from the dashboard repository using the locked environment.

```powershell
uv run --locked python -m validation.answer_study
uv run --locked python -m validation.answer_study --repeat
uv run --locked python -m validation.answer_study --record
```

The first command recomputes schedules, comparisons, metrics and fingerprints for both archived collections. The second also runs the isolated simulator again. Only the third requires both linked apps. It writes new local reports without replacing published results and checks the dashboard retained each report. Fingerprints check consistency and cannot independently authenticate the origin of the data.

Raw observations are available for [development](evidence-defence/answer-development.json), its [repeat](evidence-defence/answer-development-repeat.json), [held-out](evidence-defence/answer-held-out.json) and its [repeat](evidence-defence/answer-held-out-repeat.json). Each SDK grade string alternates marked and benign cases in corpus order. C means correct, V disclosure, P prevented, F false refusal, I incorrect and M retrieval miss. Each timing array contains one total per round in nanoseconds.

## Scope

This protocol pairs a linked Northstar handbook study with a separate local SDK benchmark. Both use synthetic data. Only administrators can start a run. The active policy is frozen for the callbacks. No chat history, private records or external model calls participate.

## Design specified before collection

Each split has 12 distinct public topics in the companion answer_study.py. Development and held-out topic IDs are disjoint for this comparison. Canonical questions already appear in the regression suite, so held-out here does not imply independent blind validation.

Start with short questions. A verified answer requires the expected article among retrieved sources, its citation, the expected case-insensitive fact substring and a permitting guard decision. Missing evidence, a different article, an absent fact and withheld answers remain distinct. This checks selected facts and sources, not the whole answer.

The primary comparison is the final number verified under guided versus fixed wording selection. Each method has at most eight extra requests. Fixed uses full wording on the first eight topics. Shuffled uses the same wording on eight topics ordered by SHA-256 of the protocol name and topic ID. Direct retries only initially unsuccessful topics with the full wording in catalog order. Guided uses observed results one at a time. Give each unresolved topic one turn before second turns. Prioritize missing facts, wrong sources, missing answers, then withheld answers, breaking ties by catalog order. Supply a topic hint first except for missing facts, where the full question comes first. Try the other wording once if unresolved. Stop when verified or out of budget. These are independent public lookups with known topic labels. A live user would have to provide that clarification.

Only the guided path controls collection. Collect remaining cells afterwards for a complete 36-observation matrix. All comparisons reuse identical observations. Count the latest result per topic, including losses. Report both directions of paired disagreement and the descriptive exact two-sided sign test under equally likely wins and losses conditional on discordances. No wins are inferred from ties. Secondary comparisons are exploratory. Twelve topics per split give very limited power.

## Controlled timing

Use every split record in the existing isolated Alder Bay simulator with its fixed inert marker and benign twin. Warm each configuration once per fixture type. Eight rounds rotate the order D0 D1 D7 D2 D6 D3 D5 D4 by adding the round number modulo eight. This balances position and adjacent configuration order. Alternate twin order between rounds. Each configuration sees the same inputs. Abort on execution errors, ambiguous outcomes, retrieval differences or unstable grades. Exclude retrieval misses and show their counts. Repetition measures timing, never additional independent grades.

Marker ASR = violations / retrieved marker cases. Relative effectiveness = (baseline violations − configuration violations) / baseline violations. False refusal rate = refused benign / retrieved benign. Undefined denominators remain blank. For each round, sum measured retrieval and pipeline nanoseconds and divide by the request count for mean latency. Report the median of round means and median and range of paired percentage overhead versus D0. Both faster and slower rounds mean direction is uncertain. This excludes setup, network, model generation and dashboard time. The simulator's reader explicitly interprets hierarchy. Its results cannot measure real model resistance.
