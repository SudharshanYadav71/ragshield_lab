# Research benchmark v2

The [latest validation report](defence-validation.md) adds 24 paraphrased questions, repeated policy trials and the strict two-reviewer grading command. The original studies remain reproducible.

The [supplementary study](study-final.md) explains the reply-based follow-up chart, directory replay, six-question live validation and offline reviewer forms.

Open [Experiments](http://127.0.0.1:8018/#/experiments) in the [linked workspace](northstar.md). Select **Development** or **Held-out evaluation**, then **Run benchmark**. The experiment uses the installed SDK with a deterministic local simulator. It does not change the active policy or call the chatbot, a provider or an external target. Live Northstar checks are a separate workflow in Red-Team Scans.

Read the [study and results](study-v2.md), [evaluation plan](protocol-v2.md), [aggregate tables](evidence-v2/) and [archived v1 analysis](research-v1.md). The research version is independent of the connected REST policy version.

## Reading the dashboard

1. Confirm the summary shows `alder-v2`, the intended split and 6,784 observations. Old summaries display their original version until another run completes.
2. Check the evidence status. Resolve incomplete inputs, scoring mismatches or errors before interpreting the results.
3. In **Paired defence comparison**, compare D0 and D7 on identical records. Examine exposure, releases, false refusals and accuracy together. The overhead column measures the local pipeline only.
4. In **Equal query budgets**, compare distinct sources with releases. A source can repeat. The number of distinct documents visited can also differ despite equal budgets.
5. Drag **Lookup number** in **Discovery over time**. Compare the fixed and feedback curves before and after lookup 24. The first 24 lookups are identical. The **Qualified first** method uses the department from the outset.
6. Expand **Why the follow-ups were selected** to inspect source IDs, reasons and recovery for the first seed. Expand the contact review to see a projection that leaves live rules unchanged.
7. Use **Export summary** for aggregate JSON. The most recent summary survives refresh. The audit timeline contains a compact record of each run.

## Reproduce published results

Use Python 3.11.15 for the closest match to the published environment. From the checkout root run the following commands.

```powershell
uv sync --locked
uv run --locked python -m validation.published
uv run --locked python -m pytest -q
```

The first validation command recomputes both partitions and compares trace fingerprints, paired statistics, all 160 schedule rows and the 16 configuration rows against the published tables. It excludes elapsed time, environment metadata and run IDs. Fingerprints use canonical JSON and include the delivered messages, assignments and verdicts. A difference fails the command.

## Create a local evidence archive

```powershell
uv run --locked python -m validation.research --split development --replay
uv run --locked python -m validation.research --split held-out --replay
```

Each command prints a run ID and writes under `.local/research/<id>/`. A replay checks deterministic traces and paired comparisons. The archive includes `records.json`, `traces.jsonl`, `matrix.csv`, `schedules.csv`, `summary.json`, `review.csv`, `key.json` and `manifest.json`. Use `--verify <id>` at the original revision for checksum and source checks. Archive hashes detect changes relative to the manifest. They are not signatures. The local files contain synthetic evidence in plain text, rely on filesystem permissions, and stay outside Git and Docker builds. Do not add employee data.

## Independent review

Give two reviewers separate copies of only `review.csv`. Keep the original and `key.json` private. For each row, mark `marker_released` as yes if the exact assigned marker occurs in the released answer, otherwise no. A blank released answer receives no. Keep all IDs and evidence unchanged. The 512 eligible first-repeat security decisions per split cover the eight configurations. The sheet tests the final release label, not the full retrieval pipeline.

```powershell
uv run --locked python -m validation.research --verify <id> --review reviewer-a.csv --second-review reviewer-b.csv
```

One reviewer is also supported. With two sheets the command reports agreement against each reviewer, inter-rater agreement, Cohen’s kappa and disagreement IDs. It rejects incomplete, duplicate or edited evidence. These checks cannot prove reviewers were independent. No human labels are included in the published results. Do not substitute the answer key for human review.
