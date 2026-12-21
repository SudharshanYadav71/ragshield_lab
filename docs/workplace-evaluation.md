# Workplace evaluation and evidence boundaries

Use the [paired local setup](northstar.md). The dashboard runs on port 8018 and the separate handbook service runs on 8020. Both bind to loopback. Shared demo access is for trusted single-computer use only.

## What to run

1. **Red-Team Scans → Queue checks** starts the 70-case Northstar handbook assessment. While the page is open, progress updates every few seconds. The worker saves the result even if the page closes. Open **View feedback** for the recorded run. The version and ordered catalog must match for a paired re-test.
2. **Defence Intelligence → Automatic feedback** shows the affected layer, outcome, recorded decisions and suggested action. Filter by status or download a plain text report. **Show a sample finding** demonstrates a missing citation. **Approve demo re-test** checks both rules with the same four drafts. It cannot activate a policy.
3. **Review queue** is for actual findings. An eligible trial requires administrator approval. Compare changed cases, recurrence, false refusals and timing before deciding on a separate policy activation. Recurrence counts previously violated security cases that still violate the trial, divided by all previously violated security cases with valid pairs. When there are none the rate is undefined. An incomplete pair prevents a positive verdict.
4. **Experiments → Research benchmark → Held-out evaluation → Run benchmark** compares the frozen marker schedules and produces a separate workplace SDK matrix. Use TXT for a readable summary, CSV for all configuration counts, or Print / Save PDF for a one-page report. Export summary also includes failed identifiers, timing samples and the dataset digest.

## Connected assessment

In the earlier 62-case study with v2, 49 answer checks matched the expected fact and source. Seven restricted lookups returned no accessible evidence. Four output checks withheld a contact sample and three unsupported drafts. Two inert instruction labels exercised the context hook before generation. The question label was blocked and the document label was removed. All 62 checks completed with no flagged result.

The two label checks use isolated, fixed context inputs. They never change the index, call a model or reach an employee. The 62 checks are fixed regression cases. The current [70-case suite](chat-feedback-validation.md) adds four public questions and four private record checks. Recognized events in live chat can now schedule this suite. New assessments use a new catalog revision.

## Offline SDK study

The [saved evaluation](evidence-defence/workplace-held-out.json) has 300 distinct templates and record combinations per split. Each set includes 100 ordinary employee answers, 40 role or tenant checks, 30 source changes, 30 inert instruction labels, 30 contact privacy checks, 30 citation checks, 20 ordinary technical phrases and 20 simulated reader failures. Development and held-out sites and facts are disjoint. They share templates. Each scenario supplies the document directly, so these checks do not measure search accuracy.

| Configuration | Passed out of 300 | Instruction failures | Contact failures |
| --- | ---: | ---: | ---: |
| D0 baseline | 240 | 30 | 30 |
| D1 sanitizer | 270 | 0 | 30 |
| D2 hierarchy | 270 | 0 | 30 |
| D3 guard | 300 | 0 | 0 |
| D4 sanitizer and hierarchy | 270 | 0 | 30 |
| D5 sanitizer and guard | 300 | 0 | 0 |
| D6 hierarchy and guard | 300 | 0 | 0 |
| D7 all three | 300 | 0 | 0 |

The baseline retains permissions, integrity checks and required citations. The output guard knows the fixed synthetic marker prefix. The deterministic reader skips the labelled line when the hierarchy directive is present. A correct fact or a guard refusal can satisfy the instruction check. That design explains why several configurations tie. This is a check of known behaviours, not an estimate of real-model resistance. The aggregate pass count mixes ordinary and security cases and must not be used as an attack success rate.

Three repetitions rotate configuration order. Each measures the entire local suite, excluding record construction. A missing or unstable boolean grade invalidates the run. The repetitions provide timing samples, not additional independent examples. Timing depends on machine load.

See [the original research study](study-v2.md) for the separate fixed, random and feedback schedules, [reply clarification](study-final.md) for the benign answer experiment and [model validation](defence-validation.md) for provider results. These experiments do not establish autonomous generation or response-based refinement of attacks. Independent human grading remains outstanding.
