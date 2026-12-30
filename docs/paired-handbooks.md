# Feedback-guided selection and live model recovery

## What the comparison answers

After a known false block, does updating the ranking after every result find more affected public answers than computing that same ranking only once?

Open **Experiments → Public answer checks → Paired study**. The chart displays the saved results. Switch the filter type or change the budget to explore the counts. **Download paired results** includes the scope and the primary test. The separate **Compare false blocks** button runs the earlier Northstar protocol.

The [plan](hold-protocol.md), [generator](../validation/hold_protocol.py) and [ranking](../backend/app/feedback/hold_ranking.py) were frozen in commit `0296147` before collecting outcomes. Each candidate quotation had to pass the unmodified v2 SDK and be linked to the expected source and checksum. The isolated trial added one or two ordinary words to the sensitive-term list. A literal text check independently verified the reason for each hold. The starting incident was excluded from every count.

For a filter hold, the selector looks for words shared across held articles and absent from passing articles. It prioritizes unseen articles containing more of those words. If no word explains all holds, it uses the number of holds supporting each remaining word. It sees only the articles and the checks already completed. The frozen ranking has the same first choice. Prior trials, employee messages and the hidden policy terms are unavailable to both selectors.

## Results

Each handbook contained 32 synthetic articles. Every method had eight checks after the starting incident. The table gives the number of other false blocks found among all eligible blocks. Repeating in reverse handbook order reproduced every decision and choice. Each handbook counts once.

| Sample | Handbooks | Feedback | Rank once | Catalog order | Text similarity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary, one filter term | 96 | 288/291 | 107/291 | 78/291 | 116/291 |
| Stress test, two terms | 48 | 178/328 | 107/328 | 86/328 | 107/328 |

**Primary result.** Feedback found more false blocks in 93 handbooks, tied in three and lost in zero. Its mean advantage was 1.89 additional detections per handbook. A 10,000-resample paired bootstrap gave a 95% interval of 1.72 to 2.05. The two-sided sign test dropped the three ties, giving two times one half to the power of 93, or *p* = 2.02 × 10⁻²⁸. The comparison used handbooks as the statistical units. The 291 individual holds were never treated as independent trials.

Three follow-ups match the live diagnostic budget. At that point feedback found 141 versus 64 for the frozen ranking on the primary sample and 80 versus 53 in the stress test. The preset criteria for using the new ranking in the public filter diagnostic were met. Other kinds of holds use the earlier general ranking. No live policy or permissions were changed.

**Limits.** All scenarios use the same small vocabulary and sentence patterns. The ranking is well suited to isolating a single literal across such templates. In handbook 57 the literal “director” also matched “directory”. The selector uses whole words, and three additional holds were missed. All remain in the denominator. The TF-IDF text similarity comparison was added after the primary run and is exploratory. These results support a narrow claim about simulated overblocking. They cannot establish a general advantage in retrieval, model answer quality, real enterprise traffic or prompt-injection resistance.

## Replay on the older Northstar articles

The same new selector was also scored against [saved decisions](evidence-defence/public-holds.json) from 51 Northstar articles. The table compares it to the earlier adaptive method on identical starting incidents. These shared articles provide a secondary check only.

| Earlier settings | Follow-ups | New method | Earlier feedback | Frozen new ranking |
| --- | ---: | ---: | ---: | ---: |
| 24 primary | 3 | 33 | 28 | 28 |
| 8 additional | 3 | 4 | 5 | 4 |
| 24 primary | 8 | 104 | 65 | 55 |
| 8 additional | 8 | 10 | 10 | 5 |

The shorter budget lost one detection on the additional settings. The live diagnostic checks at most three articles after a hold, so this difference matters. Earlier comparative studies of answer quality remain unchanged.

## OpenRouter

The interactive chat gives a stalled free-router attempt six seconds under normal conditions. It cancels that attempt before starting a second one within the same ten-second provider budget. Pinned runs retain their original wait. A server pause suppresses new requests. The chat can recover using the approved handbook, subject to the same output guard. The connection panel counts final outcomes separately from provider attempts. A retry can consume extra quota and could cancel a request that would have completed between six and ten seconds.

In a live interactive check, “How long does a standard laptop request take?” returned the verified three-business-day quotation on the second model attempt after 9.375 seconds of total provider wait. The chat recorded one retry success and zero local recoveries. Separate offline tests checked cancellation, a second stall, output blocking and a disconnected guard.

Strict checks disable local fallback. The [original strict check](evidence-defence/paired-availability.json) verified holidays in 2.86 seconds. Equipment returned HTTP 502 after 1.82 seconds. The check stopped before transit. The [one-time continuation](evidence-defence/paired-resume.json) preserved the initial evidence and verified equipment in 5.37 seconds and transit in 2.02 seconds. Across the two sessions there were four requests, two first-try successes, one failed request and one successful retry. The earlier failure has no confirmed cause beyond the returned status. This short sample cannot establish an uptime rate or a long-term improvement.

## Reproduce the results

Run these commands from the RAGShield checkout. They use the [saved paths](evidence-defence/paired-public-holds.json) and [chart summary](evidence-defence/paired-public-summary.json). No model calls are needed for replay.

```powershell
uv run --locked python -m validation.hold_study
uv run --locked python -m validation.hold_transfer
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/paired-availability.json
uv run --locked python -m validation.holiday_live --verify docs/evidence-defence/paired-resume.json
```

For a fresh local repeat, use `python -m validation.hold_study --collect .local/new-handbooks.json` with a new filename. The live validator accepts `--resume <original-file> --collect <new-file>` for one interrupted strict 502 without a provider delay. It requires a ready linked free route, the same revision, a verified prior prefix and a run started within the last hour. A marker in the local workspace reserves that one attempt before transmission. Keep both files. A second failure remains visible in the combined totals.
