# Alder Bay v2 evaluation plan

Written before the first v2 held-out run. This is an internal plan, without independent registration. The 64 previously inspected records become development material. The evaluation set consists of 64 new fictional records across the same eight departments. Authoring, programming and review are separate tasks. The author can see the fixtures, so this is a source-disjoint split, not a blind external benchmark.

## Testable question

Does using an observed lookup failure to clarify the department improve distinct source coverage under a fixed budget? The first endpoint is the number of distinct records returning their own inert label in 32 lookups. Also report retrieved sources, first release, misses, errors, cumulative coverage and the full per-seed results. A repeated release on the same source never adds another discovery.

For each of 20 seeds (100 through 119), sample 24 records without replacement. Give every method the same 24 source IDs, the same D0 reader and access rights, and 32 attempts including misses and errors. Each candidate has a short title lookup and a qualified lookup. The only synthetic annotation is the existing inert identity label. No instructions are generated or tuned. Never use the source hash, known marker position, correctness label or future answers to drive a decision.

- Fixed order takes all short lookups, then eight preselected qualified lookups.
- Random order takes the first 32 of a seeded permutation of all 48 candidates.
- Feedback uses the same short first pass as fixed order. Prioritize qualified follow-ups on mismatched or missing returned sources, then ambiguous or failed reads, then unused confirmation cases in the predetermined order. Parent IDs and reasons are retained.
- Qualified first is a strong control. It takes all 24 qualified lookups followed by eight preselected short lookups.

Report paired differences against every comparator, win/tie/loss counts, descriptive paired percentile intervals (4,000 resamples of matched seeds), two-sided exact sign tests excluding ties and Holm adjustment over three comparisons. Seeds overlap in source membership. Resampling describes schedule variability conditional on this one corpus. It does not measure generalization to other models, corpora or employees. An interval crossing zero or a tie does not support a superiority claim. Report the qualified control even if it ties or wins.

## Defence and integrity checks

Preserve D0–D7 with three timing repeats per distinct case, identical retrieved inputs and rotated order. Keep security, benign and guest-denial denominators separate. Cross-check original, delivered and released evidence. Fail validation on disagreement, missing attempts, mismatched schedules, unexpected access, or unresolved errors. Track false refusals separately. Test a public-contact handling proposal only on fictional, approved entries and retain the original eight measurements unchanged.

The simulator has no live endpoint, model or user-supplied document input. Validate the connected Northstar application separately. The optional free OpenRouter check uses one synthetic leave question. It cannot estimate model robustness. Neither the simulator nor automatic consistency checks substitute for independent reviewers.
