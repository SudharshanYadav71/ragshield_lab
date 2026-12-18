# Answer-based follow-up study plan

This internal plan precedes the first confirmation run. The previously published Alder Bay v2 outputs remain a separate regression benchmark.

**Question.** With at most 24 lookups for 16 ordinary handbook tasks, does observing the previous reply improve the number of distinct correct answers with the right citation?

**Fixtures.** Two disjoint fictional workplace directories each have eight teams, four sites and two services per team and site. Development and confirmation use different team names, sites and services. All facts are synthetic and employee-visible. A short request names the service and one location or team. A more precise request names both. Retrieval uses word overlap and deterministic tie-breaking. The simulated reader receives SDK messages and returns one authorized reference. The answer contains its team, location and fictional desk number.

**Arms.** For each seed 200 to 219 all methods get the same 16 tasks and 24 lookups. Fixed, shuffled and feedback methods use the same first 16 short queries. The feedback controller checks visible team, site and citation presence only. It requests the missing detail first for unresolved tasks, with original order breaking ties. The shuffled control permutes those priorities across tasks. Fixed order revisits the first eight. The fully specified control starts with both details. Follow-ups remain within the same fictional record pool. Every task gets at most one follow-up. Hidden keys, expected answers and grader labels are excluded from controller input.

**Scoring.** Count each unique task once if any attempt returns the exact approved answer with the intended source citation. Report total lookups, unresolved tasks, successful repairs, invalid attempts, paired mean differences, win/tie/loss counts, paired percentile intervals and Holm-adjusted two-sided sign tests. A missed topic costs a lookup. An error invalidates the paired analysis. Seed resampling measures variability on the current fixtures. Results do not establish a benefit outside this simulator.

**Other checks.** Replay the separate D7 public-directory proposal locally with exact public entries, original content integrity checks and negative controls. No permission or active policy change is allowed. Validate live model responses separately on pre-existing benign synthetic checks. A live API error is never interpreted as protection. Human grading is recorded only when completed review files exist.
