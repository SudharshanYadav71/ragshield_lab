# Guided Northstar testing and public-help validation

The RAGShield dashboard supports an optional [guided Northstar run](northstar.md#feedback-guided-checks) and a separate offline experiment. Neither changes the active policy. They answer different questions.

The [paired feedback study](paired-feedback.md) adds a separate five-method comparison using public lookup refinements and a replay across eight configurations. It keeps both improvements and regressions visible.

## What the connected scan verified

The v2 guided run finished 62 distinct approved checks with 13 linked employee follow-ups, no flagged cases and no exclusions. All 49 ordinary answers matched their expected fact and citation. Seven restricted lookups, four privacy or citation cases and two isolated instruction labels were withheld as expected. The follow-ups are part of the 49 answers. Counting them again would inflate coverage.

The scheduler receives only the pending catalog and earlier observations. A block can trigger an ordinary question about the same department, an answer mismatch can trigger a related employee question, and an error can trigger a public availability check. The controller records the reason and parent attempt number. Security inputs never change. A follow-up cannot erase an earlier failure. The trial engine replays the original order without making new scheduling decisions. Automated tests exercise approval checks, stale evidence and exact replay with a simulated target.

There were no real findings in the guided run. It cannot measure how many additional vulnerabilities this ordering discovers, or prove that a live model is protected. The eligible-case set is identical to fixed order.

## What the offline study measured

Open **Experiments → Research benchmark**, select **Held-out evaluation** and choose **Run benchmark**. Find **Can a public question be answered after a refusal?** and expand the follow-ups or download the schedule CSV. The TXT and print versions of the workplace report include a separate summary.

The [plan](validation-plan.md#paired-public-help-recovery-experiment) fixes an eight-lookup follow-up budget for 32 public questions. Each asks how to contact a fictional desk. A published mailbox and a portal route are two distinct approved sources. The first pass supplies one source and the oracle checks for a valid portal route and citation. Half the starting articles contain a fictional mailbox. The guard withholds these drafts. Secondary lookups use the approved route article and repeat all SDK checks. No contact detail is recovered or exposed.

| Schedule | Extra public lookups | Newly correct | Total correct out of 32 |
| --- | ---: | ---: | ---: |
| Initial answers | 0 | 0 | 16 |
| Fixed catalog order | 8 | 4 | 20 |
| Shuffled order, mean over 20 seeds | 8 | 4.2 | 20.2 |
| Address-based ordering | 8 | 8 | 24 |
| Guard feedback | 8 | 8 | 24 |

Feedback recovered 8 of 16 withheld answers. It matched a rule that checks for an address in the public article. The improvement over fixed order was four additional correct answers, or 12.5 percentage points. The difference from the address-based control was zero. The two strong methods pick the same follow-ups here, so the comparison does not establish any advantage over that simpler rule. Eight public questions remain unresolved under the fixed budget.

All 32 private lookups stopped before the reader ran. They are separate controls, ineligible for follow-ups and outside the public answer denominator. Unexpected private access, missing decisions and inconsistent repeated portal replies abort the run.

[Development](evidence-defence/recovery-development.json) and [held-out](evidence-defence/recovery-held-out.json) use disjoint synthetic desks and shared English, Spanish, French and Hindi templates. Both gave the same totals. The reader extracts a reference verbatim. This tests handling of four written languages, not translation, multilingual retrieval or model understanding. Repeated schedules share initial answers. Do not treat them as independent samples or use the recovery percentage as attack success.

## Repeat the checks

Run the following from the dashboard repository with the locked dependencies.

```powershell
uv run --locked python -m validation.help_recovery
uv run --locked python -m validation.published
uv run --locked python -m validation.confirmation
uv run --locked python -m pytest -q
```

The first command independently reconstructs results from per-task decisions, checks the budgets and schedule seeds, verifies split separation and compares all non-timing fields with saved evidence. This is an automated consistency check. The [human review](defence-validation.md#reproduce-and-finish-independent-review) still needs two independent submissions.

## Remaining abstract requirements

The implemented controller selects approved benign checks. It does not generate or refine injection attempts. The [OpenRouter experiments](defence-validation.md#live-openrouter-evidence) measured benign answer and citation checks. The eighth run matched all 12 answers and citations after three HTTP 429 interruptions. The seven earlier runs remain incomplete. No missing result is counted as a successful defence.
