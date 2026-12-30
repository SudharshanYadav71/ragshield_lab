# Can feedback find other public answers affected by an overbroad setting?

## Scope and selection

This is a local test of false positives in the Northstar employee handbook. It checks the effect of an overly broad output filter on ordinary, fully cited public answers. It uses no real employee messages, external services, generated instructions or changes to an active policy. These are simulated configuration errors. They do not measure malicious prompt resistance.

Use the 51 existing pinned articles and their original employee questions. Pass each article as the sole authorized source to a fresh local SDK context and check its full verbatim quotation under the same one-use evidence rules as linked chat. Require a full verified quotation range. First verify all 51 responses under the original v2 policy. Stop on any baseline mismatch.

Test one extra literal in a private copy of v2 per scenario. The primary set of 24 ordinary words was chosen after inspecting article frequencies, before running the comparison.

    people manager service approved request team portal business leave expenses identity project
    receipt employee badge device contact working pass standard eligible workplace submit desk

Keep these eight additional terms separate. No outcomes or counts from them informed the design.

    training calendar booking hours travel access schedule review

Measure the complete 51-article reference for each setting. A false positive is a previously verified public answer withheld for the synthetic sensitive-term setting. Require every other answer to have the full correct range. Repeat in reverse order and reject unstable decisions. Compare elapsed time for the same cases using paired forward and reverse passes, alternating whether the baseline or trial runs first. Report the median paired percentage change and its range. Timings cover the local context, output and evidence checks only. No production latency inference is warranted.

## Fixed comparison

The task starts after one known false hold. Choose the held article with the lowest fingerprint of the pair [incident, article ID], independent of the fixed schedule. Exclude that incident from every score. With no incident, report no run. With no additional holds report zero found and leave recall undefined.

Each method can check eight other articles without replacement. The fixed schedule uses the order of the existing employee catalog sorted by ID fingerprint. The static neighbor method ranks overlap with the starting incident once. Feedback reranks after each decision. All ties use the same fixed schedule. The two ranking methods use only the catalog and visible hold or pass decisions. They never see the trial word, reference decisions for unselected articles, or expected answers. Each observed decision must come from a fresh check that matches the reference.

Use distinct lowercase English letter sequences of at least four letters in each article. A word contributes its share of observed holds minus its share of observed passes, divided by the number of articles containing it. An empty pass set contributes zero. Sum these contributions over candidate words. The static method uses the initial score throughout. No parameter tuning after collection.

## Reporting

Compare feedback with fixed order first, then with static neighbors. Report additional holds found, false holds missed, gains and losses by setting, the cumulative counts after each check and the expected yield of eight uniform draws without replacement. Count each affected article once per setting. Keep all ties and regressions. Report the difference for each setting and the exact two-sided sign calculation for non-tied settings as descriptive only. Settings reuse articles and were selected deliberately, so their outcomes are dependent. Do not infer population significance or count the two timing rounds as independent observations.

Use the same procedures on the additional terms and report them separately. The evidence file must be replayable offline, including each selected article, decision, reference set and score. Keep timing samples separate from claims about deterministic reproduction. Save a second collection and compare all non-timing outcomes. No positive result is required.
