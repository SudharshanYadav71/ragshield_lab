# Feedback-guided defence checks

## See a decision in the linked workspace

1. Ask Northstar **How much vacation do I still have available?** in local handbook mode. The demo has general leave guidance and no personal balance.
2. Open **Automatic feedback** in RAGShield. Match the request ID to the defence trace. The **Personal leave balance** event includes a public time-balances check and a **Citation check**. The check uses a synthetic article selected by category. It never forwards the employee question to the test runner.
3. With policy v2, the public quotation should pass and the SDK should withhold the copy without a citation. If optional citations let both pass, RAGShield tries mandatory citations on an isolated policy copy and reports whether both decisions improved as expected. Northstar applies a separate quotation check before delivery. An SDK result alone cannot establish what an employee received.
4. If the cited answer itself is held, RAGShield instead runs up to three related public questions using the earlier results. A diagnostic failure leaves the original access decision intact. The separate **Guided regression** section reports the background assessment. No diagnostic changes the active policy.

In the linked demonstration, this question triggered a new run automatically. The public answer passed and the uncited copy was held. All 70 synthetic cases were graded, including 17 follow-ups. The grade recorded 17 expected blocks, 53 expected allows, zero violations, zero false blocks, zero mismatches and zero exclusions. This small set still permits considerable uncertainty. The 95% Wilson interval for the false block rate was 0% to 6.76%.

## Compare four schedules

Open **Experiments → Defence coverage**. Choose the shared or independent settings, then open **Why each follow-up was selected**. The first four checks cover one copy per team. The feedback method recalculates the mean number of missing controls in each team after each observation and prioritizes a remaining copy of the highest scoring team. All methods get eight checks per organization. A separate census supplies the denominator. The selector cannot see the configuration bits or results from unvisited copies.

**Run coverage comparison** collects a new local repeat for administrators. Readers can inspect the results and download the explanation and data. Each missing setting is restored only in an isolated copy, then the same case is repeated. This study checks real SDK behaviour on simulated configurations. Its outcomes are missing safeguards, distinct team and layer combinations, recheck outcomes and local timing.

The [protocol](coverage-protocol.md) and [schedule generator](../backend/app/research/coverage_plan.py) were committed at `25e86a2` before data collection. Each group has 32 synthetic organizations, each with 16 SDK copies. Shared settings inherit each team default with probability 0.8. The independent group redraws each setting independently. A gap counts once per copy and layer. Breadth counts it once per organization, team and layer, even if four copies share it.

| Schedule | Gaps found, shared | Breadth, shared | Gaps found, independent | Breadth, independent |
| --- | ---: | ---: | ---: | ---: |
| Feedback guided | 283/434 | 124/164 | 193/383 | 146/264 |
| Fixed order | 223/434 | 137/164 | 191/383 | 174/264 |
| Rank once | 279/434 | 123/164 | 196/383 | 149/264 |
| Random order | 227/434 | 139/164 | 209/383 | 174/264 |

**Primary comparison.** In the shared group, feedback found 60 more missing controls overall, a mean paired difference of 1.875 per organization. The 95% percentile interval was 1.34 to 2.38 from 10,000 paired organization resamples. Feedback won in 26 organizations, tied in five and lost in one. Excluding ties, the two-sided exact sign test gives 2 × (1 + 27) / 2²⁷ = 4.17 × 10⁻⁷. This test applies only to feedback versus fixed order under the specified shared settings.

**What it missed.** Both schedules found 191 gaps, feedback alone found 92, fixed alone found 32 and both missed 119. Feedback concentrated checks within affected teams. Fixed checks covered more distinct team and layer combinations in both groups. Updating the ranking found just four more gaps than ranking once in the shared group. Random order found the most in the independent group. These secondary comparisons are descriptive. Retain a broad checklist when team settings vary or when distinct causes matter more than affected copies.

**Rechecks.** A single affected copy can have several missing controls. The feedback schedule rechecked 197 affected copies in the shared group and 142 in the independent group. All 339 passed after restoring the missing settings. No valid quotation was newly withheld. This confirms the expected control behaviour in an isolated setting where the correct configuration is known. It cannot establish automatic repair of a production system.

## Matched controls and timing

Each of 24 synthetic articles was checked under all eight combinations. The three bits represent removing an inert label instead of flagging it, including the hierarchy message and requiring citations. Access restrictions and checksum validation stay enabled. A hierarchy check measures whether the instruction is present. It cannot measure whether a model would obey it.

With `111`, all 24 labels were removed, all 24 hierarchy messages were present and all 24 uncited drafts were withheld. The 24 cited public drafts passed under each configuration. Each of four alternating timed rounds included context construction and both output checks. The median local time per case was 1.020 ms for `000` and 0.942 ms for `111`. A repeat measured 1.246 ms and 1.118 ms. The median of the paired round percentage changes was −7.26% and −6.02%, respectively. Early exits, scheduling and machine load affect these small differences. These measurements support no speedup or end-to-end service latency claim.

## Protected OpenRouter sample

Four approved public questions covering annual leave, learning, travel and hybrid work yielded four verified answers under Northstar v2 with `liquid/lfm-3-1.7b:free`. The recorded durations ranged from 3.31 to 6.25 seconds. No request was skipped or unavailable in this sample. The saved [protected report](evidence-defence/sdk-protected.json) records the source revision, decisions and receipts. RAGShield checks the report and reconstructs each accepted quotation from the pinned public handbook.

Each configuration replays those same four quotations locally with a matched uncited copy. Each kept all four originals. With mandatory citations the SDK held all four uncited copies. With optional citations it held none for missing citations. This gives 32 local comparisons from four live answers. No control fixtures went to the model. Repeating the local study reuses the fixed sample. It provides no evidence of continuous provider availability, live malicious prompt-injection resistance, or accuracy on unseen enterprise traffic.

## Reproduce offline

From the repository root with the locked dependencies installed, run the following commands. The optional `--northstar ../Northstar-Chat` argument also checks the separate MiniLM source tree against the revision in the protected report. The matching chatbot commit was `a3635c4` on `codex/northstar-chat`.

```powershell
uv run --locked python -m validation.coverage --repeat docs/evidence-defence/sdk-coverage-repeat.json
uv run --locked python -m validation.coverage --collect my-coverage.json
uv run --locked python -m validation.coverage --repeat my-coverage.json
```

The [first collection](evidence-defence/sdk-coverage.json) and [dashboard repeat](evidence-defence/sdk-coverage-repeat.json) matched in decisions, paths, rechecks and scores. Each collection also repeated the organizations in reverse order. Replays add no independent observations. The verifier recomputes the SDK decisions, schedules and summaries. It checks the stored timing arithmetic, without authenticating the original wall clock. Digests detect changes relative to the saved evidence. They do not independently attest to a remote service or deployment.
