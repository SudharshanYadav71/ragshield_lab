# Public handbook spelling study

This protocol freezes the panel before the first comparison. It measures how well
Northstar answers routine questions when an employee mistypes one word.
It uses only public, fictional handbook facts and the local extractive chat.

The [panel](../validation/spelling_panel.json) specifies the group, expected article,
clean question, one misspelled replacement and required phrase. The eight
development topics may inform a repair. Keep the sixteen confirmation topics'
results closed until committing the repair. Six unsupported questions check
whether the assistant invents support for missing topics. The author knows the
questions. These are separate topics in the same handbook, not an independent dataset.

Use the linked chat under policy v2, starting at Northstar bfc6a78. Ask each clean
and misspelled question twice without conversation history, reversing order
in round two. Keep both rounds in the denominator. Require a matching public
source, complete verified quote containing the key phrase, and an allowed output
in both rounds. Controls require no evidence and no citation in both rounds.
Report unavailable or incompatible runs separately and withhold the comparison
if either recording is incomplete.

The primary outcome is the change in successful misspelled confirmation topics
out of 16. Report wins, losses, ties and a two-sided exact sign test on discordant
topics. Repeated calls are consistency checks, never extra samples. Report clean
questions and controls separately. Report median and nearest-rank p95 round-trip
latency for each build, excluding pacing. These are descriptive timings from
sequential local runs, not an estimate of isolated defence overhead.

Do not tune on confirmation results. Retain regressions and report all misses.
The study cannot establish live model reliability, injection resistance or
superiority of a feedback-guided strategy.
