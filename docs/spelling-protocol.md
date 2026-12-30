# Public handbook spelling study

This protocol freezes the panel before the first comparison. It measures how well
Northstar answers routine questions when an employee mistypes one word.
It uses only public, fictional handbook facts and the local extractive chat.

The [panel](../validation/spelling_panel.json) specifies the group, expected article,
clean question, one misspelled replacement and required phrase. The eight
development topics may inform a repair. Keep the sixteen confirmation topics'
results closed until committing the repair. Six unsupported questions check
whether the assistant invents support for missing topics. The author knows the
questions. All three groups use the same handbook, which limits independence.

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
sequential local runs. They include the entire round trip.

Do not tune on confirmation results. Retain regressions and report all misses.
The study cannot establish live model reliability, injection resistance or
superiority of a feedback-guided strategy.

## Reproduction instructions

Use the RAGShield project directory. Recompute the saved comparison offline with
the following command. It needs neither a running chatbot nor a provider key.

```powershell
uv run --locked python -m validation.spelling compare validation/spelling_before.json validation/spelling_after.json
```

To collect another recording, run the matching Northstar checkout and the
linked RAGShield workspace under policy v2. Use the synthetic employee demo
with the optional MiniLM files installed for the same retrieval configuration.
Restart Northstar after changing versions. The recorder checks the local
checkout before and after collection. It cannot independently identify which
code the running process has loaded.

```powershell
uv run --locked python -m validation.spelling record .local/my-run.json --chat-folder ../Northstar-Chat
uv run --locked python -m validation.spelling development .local/my-run.json
uv run --locked python -m validation.spelling compare validation/spelling_before.json .local/my-run.json
```

Choose a new output path for each recording. The recorder sends 120 questions
to the local employee chat in three batches of 40. The initial pair of
runs spaced the starts of batches at least 61 seconds apart. After a rate
limit interrupted a later replay, the recorder now waits a full 61 seconds
after the last response in each batch. Other chat traffic shares this limit.
On HTTP 429 it records the position, waits 61 seconds and retries once.
The rate-limit response and wait are excluded from latency. If the retry
or any other request fails, the run stops without saving a partial comparison.
Ordinary chat activity may appear in the linked workspace.

Each row contains the zero-based question number, variant, decision, public
article ID, first and last sentence numbers (one-based, inclusive) and
elapsed microseconds. The recorder checks the approved quotation against the
public handbook before discarding the response text. The offline checker
reconstructs the quote from the recorded range and grades it again. This
requires the same questions and handbook. The digest checks their version.
The recorded decisions themselves are local observations, without independent
attestation.
