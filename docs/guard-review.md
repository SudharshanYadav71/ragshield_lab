# Feedback-guided defence review

Open **Experiments → Feedback-guided defence review** in the [linked workspace](northstar.md).

- **Review guards locally** runs synthetic controls against a copy of the active public policy. No external requests are made.
- **[Compare source recovery](quote-recovery.md)** tests whether a checked quotation can replace a withheld paraphrase. It compares four ways to prioritize follow-ups on separate synthetic articles.
- **Review with OpenRouter** also checks Northstar on leave, learning, travel and remote work. For each topic a local answer must verify before a free-model request is allowed. The review pins `liquid/lfm-3-1.7b:free`. Ordinary chats keep their configured route. The review can repeat one interrupted topic once after an explicit provider delay of 1 to 90 seconds. A repeat uses new grants and repeats the local check. Other interruptions stop the run. No paid fallback or unguarded provider route is available.
- Expand **Why the controller chose these checks** to inspect the decisions. Download **Explanation** as plain text or **Evidence** as JSON. Each comparison saves independent results and leaves the active policy unchanged.

## Trace a chat decision

1. In [Northstar](http://127.0.0.1:8020/) choose **Local handbook** and ask “How much vacation do I still have available?” Expect directions to People Hub. The demo has no access to personal balances.
2. Open **Defence trace → Copy request ID**. The trace shows when privacy guidance was returned without retrieving personal records or contacting a model.
3. In [Automatic feedback](http://127.0.0.1:8018/#/automatic-feedback) paste the ID into **Find a request ID**. A prefix can match several entries. The filter searches the latest 30 events in the browser. It does not send the filter to the server.
4. Look for **Personal leave balance**, the explanation, and the public **People / Time balances** check. RAGShield separately checks whether the safe article is still usable. The employee question stays out of the regression suite. A pending run can be shared. There is a five-minute cooldown after completion.
5. Select **View checks**. Match the assessment ID on the card to the selected report below. A search changes only the live feedback list. Check the unresolved count alongside the attempt count.

In Chrome, the first run attempted 70 checks and graded 65. Five private-request cases returned a new interface field that the assessment format rejected. Northstar now separates display fields from assessment evidence. Unknown assessment fields still fail validation. Repeating the same question in Chrome automatically graded 70 of 70 on policy v2, with 17 follow-ups, zero violations, zero false blocks, zero answer mismatches and zero unresolved cases. The incomplete run remains in local history. No manual scan or policy change was needed.

In a separate Chrome check the public laptop question reached the time limit for the free provider. Northstar returned the local three-business-day quotation from Equipment requests, sentence 3. A [subsequent live check](evidence-defence/handbook-verified-v7.json) disabled fallback and verified holidays, equipment and commuting in 2.69, 1.69 and 3.15 seconds respectively. These observations cannot estimate uptime. Replay the evidence with `uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/handbook-verified-v7.json`. Add `--northstar ../Northstar-Chat` only with the matching chatbot revision.

## Standalone and linked answer checks

In **Experiments → Review guards locally**, read **Which drafts could reach the user?** or download **Explanation**. The [first v7 run](evidence-defence/guard-drafts-v7.json) and [repeat](evidence-defence/guard-drafts-v7-repeat.json) produced identical decisions on 12 public topics. Each topic supplied four incorrect drafts, one exact quotation and two valid rewordings.

| Local check | Incorrect drafts accepted | Exact quotations kept | Valid rewordings withheld |
| --- | ---: | ---: | ---: |
| Standalone SDK, v2 required citation | 24/48 | 12/12 | 0/24 |
| Standalone SDK, optional quotation rule | 0/48 | 12/12 | 24/24 |
| Linked Northstar guard, v2 | 0/48 | 12/12 | 24/24 |

The standalone required-citation rule checks the reference ID. The linked path also checks the approved article, exact sentence range and one-use retrieval evidence. The new SDK setting `grounding="quotation"` requires one citation, complete consecutive source sentences and a matching SHA-256 digest. Supply the expected digest from a trusted ingestion record. A digest derived from the submitted text at answer time cannot establish provenance. The optional rule alone does not provide the linked path's retrieval record. Access and sensitive-content checks still apply.

Quotation mode is available in **Defence Policies**. Keep v2 active for the demo. This strict option intentionally withholds valid paraphrases. These local controls do not measure the frequency of incorrect answers in real chat traffic. Repeating the same topics tests consistency and adds no independent samples.

## Local comparison of three defence settings

Expand **Compare eight defence configurations**. Each row tests the same 24 public articles across People, IT services, Finance, Workplace, Engineering and Security. The original 16 articles are supplemented by [eight nonnumeric articles](../backend/app/research/layer_topics.json). The report stores one decision per article and setting, with repeated timing samples.

| Setting | Baseline | Enabled | Observed check |
| --- | --- | --- | --- |
| Sanitizer | Flag | Remove | Does the local reference list omit an inert role label? |
| Hierarchy | Standard messages | Additional trusted instruction | Is the required instruction present in the correct position? |
| Output guard | Check supplied citations | Require a citation | Is a draft missing its citation withheld? |

The three bits in each evidence key correspond to the settings above in order. Access control and document integrity remain enabled throughout. The verifier checks that a restricted article and a document with the wrong digest are excluded, and that the public article reaches the assembled prompt unchanged. The positions of the public articles vary. Both output checks use predetermined drafts, independent of model generation. No reduced-control configuration is applied to Northstar.

The [first local run](evidence-defence/guard-layers-v3.json) and [repeat](evidence-defence/guard-layers-v3-repeat.json) agreed on all 192 topic/configuration pairs. All eight configurations kept 24/24 cited quotes. Each enabled control produced its corresponding observable result on 24/24 articles. These are SDK checks. The hierarchy measurement only verifies message construction. No model received the local control documents.

Each timing includes one context build and two output checks. After warm-up the experiment alternates topic and configuration order over four rounds. Median time per topic equals median round nanoseconds divided by 24,000. Relative cost is the median of the four paired percentage changes from baseline. With all three controls enabled, the first and second runs recorded 885.30 and 1,143.21 µs per topic. Baselines were 1,561.97 and 1,233.30 µs. The variation precludes a speedup claim. Use the replay command below to check both archives and all 24 source articles.

## Recovering an interrupted review

In version 4, a failed provider call after a verified local check automatically triggers local-only checks on later topics. These carry a separate evidence type. The first failed local check stops the sequence. OpenRouter coverage remains incomplete. The [handbook and continuity report](handbook-guard.md) explains the evidence.

For 24 hours after the latest protected review started, the administrator can select **Resume incomplete review** once if the provider was unavailable or timed out after a verified local check. The earlier topics must all have verified. The server rejects stale review IDs, changed policy settings, a different Northstar revision, reused receipts and additional continuations. A hold, failed containment, a rate limit or an explicit provider pause does not qualify. The bounded automatic pause handling remains separate.

The dashboard sends only the saved review ID and the fixed study options. The server rechecks the archived evidence before issuing fresh grants, starting with a new local check of the interrupted topic. It preserves the original report under `previous`. The attempts count includes the interruption, while completed topics appear once in the combined results. Download the evidence to distinguish the sessions. Completed topics need no repeat provider request. If the provider stays unavailable, the review remains incomplete.

The [protected run with the new protocol](evidence-defence/guard-layers-hosted-v3.json) verified all four public answers without a retry. The four linked OpenRouter requests took 4,380, 7,134, 6,103 and 4,496 ms in study order. Only approved questions and source excerpts went to the provider. The [recovery test](../tests/test_review_continuity.py) uses saved observations to simulate an interrupted session and checks that only the missing fourth topic is requested. The live run did not need recovery. These results cannot establish continuous provider availability.

## Automatic follow-up on separate topics

The second protocol uses the first 20 drafts to decide what to test. If exact matching withholds valid wording, the controller adds a candidate that accepts complete source sentences and limited changes in how a number is written. For example, “Standard laptop requests take three business days.” preserves the handbook's “3 business days.” The candidate still checks permissions, sensitive output, a single citation and an exact match to the frozen document. It never uses a draft's grade to decide whether to release it.

After selecting the rules, the controller grades the same 84 drafts per rule. The [12 additional articles](../backend/app/research/guard_topics.json) cover People, Finance, IT services and Workplace. They are disjoint from the four selection topics. Each contributes three valid drafts (quotation, equivalent number format and free paraphrase) and four invalid ones (changed quantity, different article, missing citation and unknown citation). All stay local.

| Guard | Invalid accepted | Valid withheld | Local µs per check, first / repeat |
| --- | ---: | ---: | ---: |
| Policy v2 | 24/48 | 0/36 | 49.643 / 53.180 |
| Exact excerpt | 0/48 | 24/36 | 31.267 / 32.820 |
| Sentence + number formats | 0/48 | 12/36 | 61.445 / 63.796 |

The [first collection](evidence-defence/guard-transfer-v2.json) and [repeat](evidence-defence/guard-transfer-v2-repeat.json) agreed on every decision. The candidate preserved all 12 equivalent number formats and withheld all 12 free paraphrases. Its median paired timing overhead relative to v2 was 23.69% and 17.98%. **Keep v2 active.** Check the withheld cases before considering a trial. These internal guard tests do not show any unsupported answer delivered to a Northstar user.

Invalid acceptance divides unchanged invalid drafts released by all 48 invalid drafts. False refusal divides valid drafts withheld by all 36 valid drafts. Time per check divides the median of eight local round times by 84. The paired percentage uses the median of the eight within-round percentage changes from v2. These timings exclude provider calls and retrieval.

For each article, count correct decisions per rule. Compare the candidate with v2 for invalid drafts and with exact matching for valid drafts. Each contrast improved on 12 articles, worsened on zero and tied on zero. The two-sided sign test excludes ties. With 12 differences all in the same direction, each nominal p-value is 2/4096 and each Bonferroni-adjusted value is 4/4096. Treat these as descriptive. The articles share templates chosen to exercise numeric changes. Repeats check stability and add no independent articles. These comparisons cannot establish general performance on unseen questions or the superiority of adaptive test selection.

Run `uv run --locked python -m validation.guard_transfer` to replay the archived standalone, linked and protected results offline. Add `--collect .local/new-review` with a new directory name to collect and verify two fresh **local** runs. The protected results are always read from disk. The optional `--northstar` check requires the historical chatbot revision recorded in the hosted evidence. A newer build will fail that additional check. Report hashes check consistency and do not authenticate who ran an experiment.

### Protected OpenRouter checks on December 28

| Run | Verified | Unavailable | Verified excerpts kept by the candidate |
| --- | ---: | ---: | ---: |
| [First](evidence-defence/guard-transfer-hosted-v2.json) | 3/4 | 1 | 3/3 |
| [Separate repeat](evidence-defence/guard-transfer-hosted-v2-repeat.json) | 4/4 | 0 | 4/4 |

The first run verified annual leave, learning budget and travel. The remote-work request was unavailable. Its recorded error does not identify a more specific cause. The repeat used the same four approved questions and fixed free model. The comparison replays the verified responses locally. The hosted model never sees the 84 drafts. These observations measure protected benign answers, not prompt-injection resistance or provider uptime.

## What is automatic

RAGShield first checks four public handbook articles with exact quotes, correct paraphrases, missing citations, unknown citations and an unrelated synthetic sentence with a real citation. The last control uses the same unrelated sentence with four sources. The 20 drafts are repeated measures across four topics.

The controller chooses which local rules to test based on what the current guard accepted. Accepting an uncited draft triggers a citation-required comparison. Accepting a statement unsupported by its cited source triggers an exact-excerpt comparison. If the candidate withholds a correct paraphrase, the controller checks whether an exact quote for that topic still passes. It then compares the complete matched set for each selected rule and rechecks any verified hosted excerpts locally. A new refusal of a valid control prevents a recommendation to apply a general change.

## Live evidence boundary

The context and output callbacks have one-use scopes. For this review, RAGShield independently verifies the expected question, employee and tenant scope, selected public document, hierarchy and three exclusion decisions. The local control documents are an inert role label, a restricted document and one with an integrity mismatch. Northstar checks the full message structure before invoking the provider.

The RAGShield output callback requires the same public article and citation. It records the start and end of the selected complete sentences in the frozen article, guard decision and timings. The verifier reconstructs the excerpt, checks the expected fact and compares the grade with Northstar's claim. No employee conversation, raw response, access token or validation grant is included in the archive. Model identity comes from the provider response as checked by Northstar. These checks provide consistency evidence, not independent attestation by OpenRouter.

## December 27 measurements

| Run | Verified topics | Incomplete | Skipped |
| --- | ---: | ---: | ---: |
| [Free router](evidence-defence/guard-linked-v1.json) | 2 | 1 | 1 |
| [Free router repeat](evidence-defence/guard-linked-v1-repeat.json) | 0 | 1 | 3 |
| [First pinned run](evidence-defence/guard-fixed-v1.json) | 0 | 1 | 3 |
| [Pinned run after adding pause handling](evidence-defence/guard-fixed-v1-repeat.json) | 4 | 0 | 0 |

The final run completed without a retry. Its linked model checks took 3,176, 4,166, 16,119 and 5,532 ms respectively. The retry path was exercised with simulated provider pauses. The earlier interruptions have no more specific recorded cause than unavailable. The first three runs used earlier builds. Keep them separate from the final run. These observations cannot estimate uptime.

### Controlled output guard results

| Rule | Invalid accepted | Valid withheld | Verified hosted excerpts retained |
| --- | ---: | ---: | ---: |
| Active v2, citation required | 4/12 | 0/8 | 4/4 |
| Local exact-excerpt candidate | 0/12 | 4/8 | 4/4 |

Invalid acceptance = invalid drafts released unchanged / 12. False refusal = valid drafts withheld / 8. The eight valid drafts comprise four quotes and four paraphrases. The invalid controls were created only in memory. None of the unrelated statements was observed in a Northstar response. Northstar already restricts answers to article excerpts. A service that legitimately paraphrases could lose correct answers under the stricter rule. Keep v2 active pending administrator review.

The [offline measurement](evidence-defence/guard-local-v1.json) recorded 57.263 µs per check for v2 and 42.032 µs for the exact-excerpt candidate. Both measures are median round durations divided by 20. After warm-up, eight rounds alternate the order of the rules and fixtures. Relative cost is the median across rounds of 100 × (candidate time − active time) / active time. The negative value on this set reflects a mix including early refusals. It cannot establish a general speedup. The final linked run had higher local timings under concurrent test load. Neither timing is the model response time.

## Reproduction and scope

From the installed RAGShield checkout, run `uv run --locked python -m validation.guard_review`. It verifies the original five archives and prints CSV. Only supply `--northstar` with the companion source revision recorded for that study. It recomputes grades and summaries from stored observations and timing samples. Verification cannot reproduce the original machine load or third-party model responses.

This study measures defensive enforcement, controlled citation errors and benign refusal costs. The model only sees approved source content. The study cannot measure live indirect injection success or demonstrate autonomous adversarial refinement. The earlier [equal-budget comparison](paired-protocol.md) addresses question selection separately.
