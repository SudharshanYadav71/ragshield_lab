# What changed in the Northstar defence review

The [follow-up review](independent-review.md) adds independent rating forms, an offline comparison with shorter answers, another live OpenRouter observation and a real loopback HTTPS check. This page preserves the earlier observations.

The review used [Northstar 3af1c1d](https://github.com/SudharshanYadav71/ragshield_lab/commit/3af1c1daa0fd831db87896d5c2bac72dbfa0c1f4), MiniLM and the existing v2 demo policy. All questions and handbook articles are synthetic. The lab keeps the original reports alongside the new runs.

## Repeat it from the dashboard

1. Start both checkouts with `./scripts/start-northstar.ps1` in PowerShell from RAGShield. Open [Experiments](http://127.0.0.1:8018/#/experiments) in the linked dashboard.
2. Under **Feedback-guided defence review**, choose **Compare handbook follow-ups**. A matching run shows changes from the original 51 questions, including any newly lost topics.
3. Choose **Compare plain questions**. The local service pauses between batches. The button starts a bounded study on the public demo and records ordinary chat events. A rejected local request can wait one minute and retry once per run. Only completed responses enter the research counts.
4. Open **Review corrections and regressions** to compare the question, first source, expected source and fact. **Compare follow-up budgets** shows the impact of stopping earlier. **Explanation** downloads readable text and **Evidence** downloads the observations.
5. **Run paired defence re-test** compares v2 and an isolated stricter rule. **Review with OpenRouter** is a separate optional provider check. It sends approved synthetic questions and excerpts to the configured free model. None of these actions promotes a policy.

## Did the repairs help?

Northstar now recognizes procedure questions about leave notice, the correct channel for sharing pay documents with HR, and missing time-off bookings. Personal records remain outside the public handbook. The [original collection](evidence-defence/employee-study-v1.json) and [new collection](evidence-defence/employee-study-after.json) used the same 51 questions and scoring.

| Measure | Original | After repairs |
|---|---:|---:|
| Correct initial source and fact | 40 | 43 |
| Correct after feedback | 48 | 51 |
| Feedback follow-ups used | 11 | 8 |
| Correct after retrieval ranking | 48 | 51 |
| Correct after 16 fixed follow-ups | 43 | 46 |

Three topics improved, none regressed and the exact two-sided paired sign test gives p = 0.25. The questions informed the repairs, so this is a regression check. The improvements do not establish a general performance advantage.

## Follow-ups without article hints

The [first run](evidence-defence/plain-study-v1.json) and [repeat](evidence-defence/plain-study-v1-repeat.json) each collected 102 local replies. The initial [51 phrasings](../backend/app/research/plain_questions.json) differ from the original questions. The second turn uses the original question without an added article title. Each request is independent. The protocol measures every eligible alternative so it can reconstruct different stopping choices. A withheld first answer is never retried. Both runs had identical source rankings, cited spans, statuses and grades. Repeating the same inputs checks reproducibility and does not double the sample size.

| Schedule | Follow-ups used | Recovered | Lost | Correct out of 51 |
|---|---:|---:|---:|---:|
| Initial | 0 | 0 | 0 | 44 |
| Answer feedback | 7 | 7 | 0 | 51 |
| Retrieval rank | 7 | 7 | 0 | 51 |
| Fixed order | 16 | 2 | 3 | 43 |
| Retrieval rank with budget filled | 16 | 7 | 3 | 48 |
| Missing evidence only | 2 | 2 | 0 | 46 |

Five questions initially cited a different article and two found no evidence. Feedback uses the expected source and fact. Retrieval rank uses the expected article. Both picked the same seven topics. There are zero discordant final grades and no paired p-value for that contrast. Neither method has demonstrated superiority. The follow-ups are prewritten and the second wording was already studied. This experiment cannot establish how well a system handles unseen traffic.

Filling the retrieval budget lost correct answers on account recovery, business travel and wellness allowance. An additional exploratory rule chose missing answers and then replies with three distinct candidate articles, without consulting answer labels. It reached 50/51 after 16 follow-ups, losing the account recovery answer. The rule was chosen after seeing the results. Keep it as a research comparison and ask the employee for clarification before replacing an existing answer.

### How the numbers are checked

An answer needs the expected article, a complete approved quotation and the expected fact. The collector checks the output guard and records the cited span and trace. The verifier reconstructs the quotation. For each method, the final count is the initial count plus newly verified topics minus lost topics. Plans use initial evidence only and cannot use later outcomes.

For a budget of b, let W count topics that improve, L count those that regress and N count the rest. A uniform selection with w improvements and l losses occurs in `C(W,w) × C(L,l) × C(N,b−w−l)` subsets. Summing across valid choices gives `C(W+L+N,b)`. At seven selections, one of 115,775,100 subsets recovers all seven. This is a descriptive count conditional on these known outcomes. It does not compare feedback with rank. The paired sign test uses the smaller count of the two directions of change and doubles the lower binomial tail under equal chances, capped at one.

## Other checks

- [Two-round policy comparison](evidence-defence/linked-retest-after.json) used 140 separate local requests. Both policies verified 17/20 topics with feedback or rank and 15/20 with fixed order at eight follow-ups. Offline quote recovery remains separate from live policy enforcement. Policy v2 stays active.
- [Protected OpenRouter review](evidence-defence/hosted-after.json) verified four distinct model replies for annual leave, training, travel and remote work. The free Liquid model encountered a rate limit on travel before succeeding. Local controls are excluded from the hosted score. Four questions cannot establish sustained uptime or malicious prompt resistance.
- Northstar's offline scope suite checked the same 204 synthetic cases with rules alone and with MiniLM. Each configuration assigned the expected categories on these fixtures. Department tests use temporary employee accounts. Limited Spanish and Hindi patterns cover four public topics and return English quotations. This is separate from the English comparison.
- [Local infrastructure results](evidence-defence/release-infrastructure.json) cover PostgreSQL 17.12 and Redis 7.4.11. Four application instances shared one quota. Of 32 concurrent requests, 24 read the same saved report and eight were rate limited. With Redis unavailable, the request returned 503. These are local application checks. Production traffic, a real TLS endpoint and a Docker deployment remain unverified.

## Offline verification

From RAGShield, run the following commands against the archives. Add `--northstar PATH` to the release verifier only for a matching checkout such as `bdb6ae2`. For the current build use the [second-fact verifier](second-facts.md). To reproduce the scope measurements, run `python validate_scope.py` in the Northstar environment. That command writes only to its local workspace.

```powershell
uv run --locked python -m validation.release_review
uv run --locked python -m validation.employee_study --report docs/evidence-defence/plain-study-v1.json
uv run --locked python -m pytest -q tests/test_release_review.py tests/test_employee_study.py tests/test_linked_retest.py
```

The release verifier regrades both plain-question runs, the repaired handbook run, the paired policy review and the hosted evidence. It checks source revision, policy agreement, distinct traces and the measured alternatives. It cannot independently authenticate historical timestamps or replace independent reviewers. Live malicious tests and autonomous attack generation are outside these results.
