# Research Validation

Start the [linked installation](northstar.md), then open [Research Validation](http://127.0.0.1:8018/#/research-validation). Administrators can run checks, request a free-model sample and save a study. Readers can inspect and export saved results. Opening the page never contacts a model.

## 1. Check the handbook and follow the feedback

1. Click **Run autonomous defence checks**.
2. Under **Handbook**, check the policy version and open **Review public quotation decisions**. A supported quotation should pass. Its uncited copy should be held under v2. These checks run against a local snapshot of the policy on approved public articles. They do not measure retrieval or model behaviour.
3. Run again to prioritise pending issues, then the least visited topics. Within that group the controller ranks questions by similarity to earlier holds. Each run checks up to 12 topics. A policy change resets this history. With no outstanding issues, five runs cover the current 51 topics.
4. Under **Isolated simulation**, open **Selection order and paired rechecks**. The controller covers 12 departments across sanitizer, hierarchy and output decisions. A deliberately broad rule holds a harmless workplace word. Each case is checked again in a separate policy copy without that restriction. Previously held pairs come first on the next run. The controller stops at full coverage or the check budget.
5. Review unresolved cases before proposing policy changes through the normal approval process. The page cannot activate a policy.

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
