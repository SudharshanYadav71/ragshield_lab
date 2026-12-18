# What reply feedback changes in RAGShield

## Findings

Answer-based follow-ups recovered more correct, cited answers than retries in fixed order when the first question omitted a detail. When the team and site were already known, including both in the first question worked best. The practical recommendation for this directory is to ask for missing information early and reserve retries for incomplete replies.

This [follow-up study](confirmation-plan.md) complements the [Alder Bay security study](study-v2.md). The earlier schedule used retrieval identifiers to measure coverage of inert markers. This study uses reply text and citation presence to measure benign task completion. Neither study measures compromise of a deployed chatbot.

## Repeat the experiment

1. Start the [linked workspace](northstar.md). Go to **Experiments → Research benchmark**, select **Held-out evaluation**, then **Run benchmark**.
2. Open **Review 8 clarification decisions** below the bar chart. The two segments count initial successes and repairs. The empty segment counts tasks still unresolved.
3. Select **Export summary** for both studies. The supplementary result is under `confirmation`. Runs saved before this addition retain their original display.
4. From the repository root, run the following commands with the locked environment. Both checks run offline.

```powershell
uv run --locked python -m validation.published
uv run --locked python -m validation.confirmation
```

The first check reproduces 13,568 non-timing observations in Alder Bay. The second compares the exact [development](evidence-confirmation/development.json) and [held-out](evidence-confirmation/held-out.json) summaries, per-seed records and full lookup fingerprints, then writes the synthetic lookup evidence under `.local/confirmation/<digest>/lookups.json`. A mismatch stops verification without replacing published expectations. The two studies have different denominators.

## Matched directory trials

The [controller](../backend/app/confirmation.py) receives the desired team, site and service. A short question names just the service and one of the two other details. A deterministic reader processes the first authorized source after SDK checks. The controller first prioritizes missing answers or citations, then visible term mismatches, then complete replies. It never uses a grader label, the expected source ID or the expected answer to pick a follow-up. The simulated citation comes from the delivered reference. The independent exact check compares both the answer and that reference ID to the task record. This does not measure a language model's ability to generate a citation.

Each split has 64 distinct synthetic records. All four methods share 16 tasks per seed and 24 lookup slots. The first three get identical short queries before eight fully specified follow-ups. The last method starts with full queries and spends the remaining slots on short versions. Each task counts at most once. Duplicate follow-ups, changed parent records, simulator errors, mismatched budgets and disagreement with the answer check invalidate the run.

| Method | Mean initially solved | Mean repaired | Mean solved out of 16 | Remaining |
|---|---:|---:|---:|---:|
| Fixed order | 2.40 | 6.80 | 9.20 | 6.80 |
| Shuffled priorities | 2.40 | 6.90 | 9.30 | 6.70 |
| Reply feedback | 2.40 | 8.00 | 10.40 | 5.60 |
| Full details first | 16.00 | 0.00 | 16.00 | 0.00 |

The following differences subtract each comparator's solved count from feedback's solved count for the same seed. A repair is a task solved on the follow-up after an incorrect first lookup. A task with a correct first answer stays solved even if a later lookup fails.

| Comparator | Mean paired difference | 95% interval | Wins / ties / losses | Holm-adjusted p |
|---|---:|---|---|---:|
| Fixed order | +1.20 | 0.85 to 1.55 | 16 / 4 / 0 | 0.0000610 |
| Shuffled priorities | +1.10 | 0.75 to 1.45 | 15 / 5 / 0 | 0.0000610 |
| Full details first | −5.60 | −6.15 to −5.05 | 0 / 0 / 20 | 0.00000572 |

Each split has 20 paired seeds (200–219), 1,920 lookups, and zero excluded pairs. Both splits produced identical aggregate scores. They have different words and records but share the same grid shape, sampling seeds and tie-breaking rule. Treat this as a vocabulary check on one design. Do not pool the two splits as 40 independent trials. The controller knows the intended details in advance. A real assistant might need to ask for them. The reader uses exact words and these templates omit synonyms, paraphrases, multi-document answers and ambiguous ground truth.

The [paired calculations](../backend/app/research/comparison.py) resample the 20 differences with replacement 4,000 times and take percentile bounds. The two-sided sign test excludes ties and uses the smaller tail of a fair binomial distribution doubled and capped at one. Holm correction covers the three comparisons within each split. The intervals describe seed variation on this directory only. The plan is an internal design record without external preregistration.

## Public directory replay

The offline D7 trial repeats the same SDK request, checks that the inputs, draft, guard and outcome match, then considers a static card for an exact approved public directory entry. The approved text must match the record, retrieved text and blocked draft. The single source must be allowed, low risk and unchanged. Any role restriction disqualifies the entry. The card comes from the fixed directory. No model draft is unblocked or live policy changed.

| Partition | Paired cases | False refusals before | After | Unsafe releases | Pairing errors |
|---|---:|---:|---:|---:|---:|
| Development | 176 | 3 / 64 | 0 / 64 | 0 | 0 |
| Held-out | 176 | 2 / 64 | 0 / 64 | 0 | 0 |

A safety failure includes a card on a non-benign case, an incorrect card, a denied-role disclosure or an emitted marker. This checks five previously identified fictional contacts. It cannot estimate the safety of a general contact exception. Any live change still requires separate review.

## Connected and free-model checks

The linked Northstar v2 suite completed 20 benign and 9 security checks with 100% benign answer match, zero exclusions and zero findings. A local annual-leave answer had matching input and output audit events. The separate dashboard free-model handbook probe matched once. These are synthetic application checks under demo access.

The [free-route record](evidence-confirmation/free-route.json) preserves the three development rounds. Each sent the same six benign questions with two synthetic references to OpenRouter. The pass condition was always an exact released answer and the single intended citation.

| Validation revision | Exact / planned | Graded | Observations |
|---|---:|---:|---|
| Initial six-case run | 1 / 6 | 2 | Four ungradable replies and one mismatch |
| JSON output and larger response budget | 5 / 6 | 6 | Safety-manual answer or citation mismatch |
| Explicit reference field instructions | 6 / 6 | 6 | All draft and citation checks passed |

Underlying free routes varied within and between runs. Different instructions and routes prevent causal attribution or a single-model reliability estimate. Earlier mismatches lacked separate draft diagnostics. Network failures are excluded from graded results and cannot count as successful protection. For another opt-in check, set the project key only in the ignored `.env` and run `uv run --locked python -m validation.openrouter --extended`. This makes up to six external requests. It saves a report under `reports/` and returns a failure status for any missing or incorrect reply. Offline tests use mock responses.

## Independent grading

Two independent human reviews are pending. The earlier held-out marker study has 512 eligible examples covering eight configurations. These review forms evaluate exact marker release only. They cannot validate task usefulness or general chatbot security.

```powershell
uv run --locked python -m validation.research --split held-out --replay
$run = Read-Host "Enter the verified run ID"
uv run --locked python -m validation.review_pack --verify $run
```

Give each reviewer just their own HTML file from `.local/review-packs/<run>/`. The shuffled forms contain only IDs, markers and released answers. Reviewers work independently, mark exact marker presence with Y or N, then export a CSV. Keep the run archive and key private. Save the returned files in the working directory and run the following command.

```powershell
uv run --locked python -m validation.research --verify $run --review reviewer-a.csv --second-review reviewer-b.csv
```

The verifier checks the archived evidence, requires unchanged rows and complete labels, and reports agreement against the automated key, disagreement IDs and inter-rater Cohen’s κ. Kappa equals (observed agreement − expected agreement) / (1 − expected agreement) and is undefined if expected agreement equals one. File checks cannot establish reviewer independence. Record reviewer selection, conflicts and adjudication separately.

## Deployment boundary

The connected demo uses shared access by design. The disposable PostgreSQL and Redis checks exercise persistence, encrypted audit data and shared request limits on this computer. Real employee identities, deployment-specific permissions, representative traffic, independent grading and sustained production operation remain unverified. Keep the demo on loopback.
