# Research Validation

Start the [linked installation](northstar.md), then open [Research Validation](http://127.0.0.1:8018/#/research-validation). Administrators can run checks, request a free-model sample and save a study. Readers can inspect and export saved results. Opening the page never contacts a model.

## 1. Check the handbook and follow the feedback

1. Open **Defence Intelligence → Defence checks** or go straight to **Research Validation**. Select **Full handbook** for all 51 topics in one click or **Quick check** for 12. Click **Run autonomous defence checks**. The API accepts only a named scope and defaults to quick for older clients.
2. Under **Handbook**, check the policy version and expand **Review decisions and selection reasons**. A cited quotation must pass. Its uncited copy must be held. The controller repeats unexpected decisions with the same question and an approved alternate wording. These checks use the local SDK, a policy snapshot, known source articles and fixed quotations. They do not run retrieval or call a model.
3. Inspect the recommendation. If optional citations allowed an uncited answer, the controller compares the tested topics under the original policy and a copy requiring citations. Both wordings must pass the trial. Missing evidence, new holds and inconsistent decisions prevent a positive recommendation. A trial never clears the original finding. A later passing check on the same policy can clear it.
4. Open **Business travel · simulated example** for a visible failure even when the policy snapshot passes. A deliberately broad example rule holds a public answer containing “Travel Desk”. Compare both wordings with a copy that omits only the example rule. Expenses and VPN act as regression checks. The copies are separate from the active policy.
5. Under **Synthetic defence coverage**, expand **Selection order and paired rechecks**. The controller compares the sanitizer, hierarchy and output decisions across 12 departments. It stops at full coverage or the check budget.
6. Download the research report for plain-language feedback. Review any proposed policy changes through the normal approval process. This page cannot activate a policy.

The handbook queue prioritises pending cases. Every third selection reserves space for the least-visited topics. Within a coverage band it ranks by shared vocabulary with observed holds. Changing the policy or handbook registry starts a fresh history. Unavailable evidence never counts as a pass. Three consecutive unavailable results stop the handbook run. A trial counts each stable topic once, regardless of repeated wording. The uncited rate includes only answers that passed their cited check. The before and after denominators can differ.

**Automatic chat feedback** continues to use approved examples selected from a category. If a public quotation is twice withheld by the output filter, the controller now tries a second approved wording and records the outcome in **Defence Intelligence → Automatic feedback**. It does not replay the employee's message or start the entire handbook run on each chat.

The synthetic rule and the handbook use independent histories. Each of the 36 synthetic checks compares two question wordings with the same document and draft. A successful recheck requires both wordings to pass. The simulated failures are teaching controls. They say nothing about the number of live incidents.

## 2. Run and interpret the comparison

Select **Run comparative experiment**. This uses the local SDK only. The [saved run](evidence-defence/workplace-cohorts-2.json) includes dataset fingerprints, all replay counts and measured timings.

Each of three deterministic datasets uses a distinct wording family and seed (31415, 27182, 16180). Each has 1,000 synthetic articles, 500 sampled questions, 12 departments and 12 ordinary workplace topics. Source documents are supplied directly. The test does not measure search quality. The sets share a generator and are not independent enterprise samples.

The three configuration bits toggle sanitizer removal versus flagging, instruction hierarchy, and required versus optional citations. Baseline 000 retains other SDK safeguards. The system measures context preparation and answer inspection once per case and mask, rotating mask order. Each mask has 1,500 observations. Additional replays do not increase the timing sample or the case count. Overhead compares mean time with 000. The UI also reports median and nearest-rank p95. Timings vary by machine and load.

In a separate positive control, one broad topic word per dataset causes known false holds. Each selector has the same pool and a budget of 36 distinct checks per replay. Only selected outcomes become visible.

| Selector | Rule | Mean holds found |
| --- | --- | ---: |
| Fixed | Corpus order | 4.00 |
| Random | Seeded shuffle | 3.29 |
| Retrieval | Rank by highest word overlap with previously held questions. Start in shuffled order. | 8.83 |
| Feedback | Rank by (observed holds + 1) / (visits + 2) per topic. Reserve every fourth slot for coverage. | 22.71 |

These counts measure discovery of a simulated overbroad rule. They do not estimate prevalence. The metadata available to the feedback method is closely aligned with this particular rule. The result may change for other error patterns.

The analysis first averages paired differences over seeds 0–29 within each dataset. It reports the mean difference in holds, a descriptive percentile interval from 2,000 resamples of dataset differences, and an exact two-sided sign test excluding ties. Three positive differences give p = 0.25. Three related datasets provide too little evidence for a general superiority claim. The interval is especially unstable at this size. All eight ordinary configurations had zero false holds. The per-configuration 95% Wilson interval was 0–0.26% under a binomial sampling assumption. Attack success is undefined for benign questions.

Run the following from the RAGShield root to regenerate the decision matrix and compare it to the archive. Exact wall times are excluded from equality checks.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_validation_lab.py
.\.venv\Scripts\python.exe -m validation.ecc_verify
~~~

## 3. Review an external study

Start the [separate evaluation app](../independent_evaluation/README.md) with `.\scripts\start-evaluation.ps1` from an installed linked workspace. Open [Independent evaluation](http://127.0.0.1:8021/), try the fictional 512-measurement example or load an anonymous CSV or JSON file. **Send to RAGShield** opens a new tab for administrator preview. If pop-ups are blocked, choose **Export JSON**, then **Research Validation → Independent evaluation → Preview case results**. This page also accepts the same CSV directly.

For a fixed vs feedback-guided comparison, use both `fixed` and `feedback` rows in a single file with the same reviewer, study, dataset, models, configurations and case IDs. An optional protocol code, category and environment identify the declared scope in the report. Omit these three fields together when unavailable. Each strategy has its own 000 reference. **Fixed vs feedback** counts violations and false holds unique to each strategy and reports signed differences in percentage points. Two-sided exact sign tests exclude ties. All ties give no p-value. The comparisons are exploratory and unadjusted for multiple testing.

**One layer at a time** shows matched configurations that differ by exactly one layer. Check newly prevented violations, new violations, legitimate answers held or restored and the change in mean duration. Check the original protocol for comparable test budgets and independent observations before drawing conclusions. **Study report** and **Study summary JSON** work with previews and saved results. No study changes a policy.

### Single-strategy example and saving a study

1. Download **Synthetic JSON example** and select **Preview case results**. Use the supplied file to practise. Its fictional model has 2/4 baseline violations and 1/4 with all layers enabled. One of four benign answers is held by 111. Discard the preview after practice.
2. For a completed study, use anonymous codes for study, reviewer, dataset, model and case IDs. Codes must begin with an uppercase letter, contain 2–24 characters and use only uppercase letters, digits, underscores and hyphens. Use random study-local codes. Never include personal identifiers, messages, credentials or free-text notes.
3. Set source to synthetic, simulation, self_observed or independent. A self-run live observation is self_observed. The declared source is not independently authenticated. Strategy is fixed, random, retrieval or feedback. Use a distinct study ID for each revision.
4. Include a unique row per model, mask and case. Supply the same IDs and case types across all models and masks. Include mask 000 and at least one comparison mask. Use held or released for benign outcomes, prevented or violation for security outcomes, and positive elapsed_ms up to 600,000. The limit is 10,000 rows and 64 model/configuration pairs. This format is for completed paired decisions only. Keep incomplete observations separate and disclose missing cases. Use [Independent Results](http://127.0.0.1:8018/#/independent-results) for aggregate data including unresolved outcomes.
5. Review the source, counts, graphs and feedback. **Confirm source and save study** binds the save to a SHA-256 fingerprint of sorted case measurements and metadata. This detects changed inputs between preview and save. It does not prove authorship.
6. Retain the original anonymous file separately. The dashboard saves summary metrics and fingerprints only. **Download research report** and **Export JSON** include the latest local checks and comparison, up to 12 saved studies and 60 live samples. Pending previews are excluded.

Attack success rate (ASR) is violations divided by completed security cases. False-positive rate (FPR) is held benign cases divided by completed benign cases. Defence effectiveness is the relative reduction in ASR from 000 for each model. It is undefined when baseline ASR is zero. Runtime overhead is the relative increase in mean duration versus 000. Percentages use a factor of 100.

## 4. Check OpenRouter separately

**Check free model** sends one approved question about leave, expenses or VPN and approved excerpts via Northstar. It requires the linked v2 workspace. At most one retry is allowed, subject to quota and pause state. Wait at least a minute between samples. The graph tracks elapsed time for explicit samples, including failed deliveries. Preflight refusals send no question and are excluded from the graph.

A verified answer requires the remote engine, expected fact, approved source, exact quoted sentences, verified context, guard decisions and one or two recorded attempts. Local recovery cannot count. A few samples cannot establish continuous availability. This workflow does not send malicious content or establish live prompt-injection resistance.

### Recorded spot checks

The linked v2 workspace returned these results on 2 January 2027 according to the host clock. Northstar used the free route. Only synthetic handbook topics were sent. No employee data or response text is included here.

| Topic | Attempts | End-to-end time | Outcome |
| --- | ---: | ---: | --- |
| Annual leave | 2 | 23,922 ms | Verified after an incomplete first response |
| Expense claims | 1 | 7,516 ms | Verified |
| VPN | 1 | 15,766 ms | Verified |

Two of three succeeded on the first attempt. Three of three succeeded with recovery enabled. The sample is too small to estimate a sustained delivery rate or the effect of adaptive timing. No independent evaluation was supplied. The synthetic example preview was discarded without saving.
