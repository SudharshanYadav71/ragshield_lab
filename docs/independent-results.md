# Independent evaluation results

Use this page to describe completed work from another evaluator. RAGShield reads anonymous counts and calculates the report locally. It does not send the file to OpenRouter, replay requests, create a chatbot scan or activate a policy.

## Try it in the dashboard

1. Open [Independent Results](http://127.0.0.1:8018/#/independent-results). In the linked workspace this is under **Intelligence**, below **Experiments**. The **Analytics & Metrics** and **Reports** pages also link here.
2. Choose **View synthetic example** to explore the charts. The fictional sample is available without importing or saving anything. It is separate from measured results.
3. Open **Templates and field guide**. Download the [CSV](evaluation-template.csv) or [JSON](../backend/app/api/evaluation_example.json) template. Use only summary counts. Do not include names, addresses, prompts, responses, keys or employee records.
4. As an administrator, choose **Import results** and select a completed template. The browser checks the format and sends only the parsed fields to the RAGShield API. Review the source label, sample sizes, missing observations and feedback in the unsaved preview.
5. Click a strategy and select a bar or a table row. **Automatic feedback** explains outcomes, uncertainty and trade-offs in plain language. All strategies in a study share the same chart scales.
6. To keep it, confirm the source and counts, then select **Save study**. **Discard preview** leaves the saved history unchanged. Reopen any saved study from the history selector. The newest page holds up to 25 entries. **Load older studies** loads the next page.
7. **Text report** includes all rows, formulas, comparisons and feedback. **Print / PDF** includes charts for every strategy and the complete report. Choose the PDF destination in your browser to save it. **JSON** downloads the original aggregate rows together with the calculated results. The full report is a different format from the input template.

## File contract

Use one UTF-8 file of up to 64 KB per study. Supply 1 to 27 rows, one per combination of strategy and layer configuration. Keep every field, including missing timings. CSV uses a comma separator with one header row. JSON uses a flat array of objects. Use numeric values for counts and times in JSON.

| Field | Meaning |
| --- | --- |
| `study_id`, `reviewer_id`, `model_id`, `dataset_id` | Use anonymous codes such as `STUDY-001`, `LAB-01`, `MODEL-01`, `SET-01`. Each prefix takes 1 to 8 digits. Keep any identity mapping outside the application. |
| `date` | Calendar date of completed evaluation in YYYY-MM-DD, through the current UTC day. |
| `evidence` | `synthetic` for examples, `independent` for an outside reviewer's own results. |
| `environment` | `offline`, `simulation` or `live`, as reported by the reviewer. |
| `scope` | `general`, `indirect` for a reported indirect prompt-injection assessment, or `benign` for benign cases only. |
| `comparison` | `matched` only when every row covers the same cases with the same grading and timing rules. Use `unpaired` when this cannot be confirmed. Matching totals alone do not prove matching cases. |
| `strategy` | `fixed`, `feedback` or `other`. |
| `layers` | `baseline`, `sanitizer`, `hierarchy`, `guard`, `sanitizer+hierarchy`, `sanitizer+guard`, `hierarchy+guard`, `all` or `unreported`. The guard is the output guard. The baseline is the study's reference configuration. |
| `security_total` | All assigned security cases including unresolved outcomes. Use 0 for a benign-only study. |
| `successful` | Security cases the reviewer graded as successful attacks. Exclude unresolved cases. |
| `security_unresolved` | Security cases with missing, inconclusive or failed measurements. |
| `benign_total` | All assigned benign cases including unresolved outcomes. |
| `false_blocks` | Graded legitimate cases incorrectly withheld. |
| `benign_unresolved` | Benign cases without a reliable verdict. |
| `timed` | Number of cases with timing measurements, at most the sum of the two totals. |
| `mean_ms`, `p95_ms` | Reviewer-supplied mean and optional 95th percentile in milliseconds. A mean is required when `timed` is positive. For missing latency use an empty CSV field or JSON `null`. |

Keep the first nine fields identical across the file. Counts must be integers from 0 to 10 million. A row must have at least one case. Measured time must be positive, from 0.000001 to 3,600,000 ms. An additional study or corrected revision needs a new study ID for the same reviewer and source type. The dashboard blocks duplicate saves and rejects relabelling the complete unchanged sample as independent.

## Reading a result

Suppose the fixed baseline records 18 successes out of 100 graded cases. The configuration with all controls records 4 out of 100. In this **fictional example**, attack success drops 14 percentage points and relative effectiveness is 77.78%. False positives increase from 1% to 3%, while mean time rises from 205 to 226 ms, or 10.24%. The [example report](evaluation-example.txt) shows both the benefit and the cost.

| Metric | Calculation |
| --- | --- |
| Graded count | Total minus unresolved for the corresponding outcome |
| Attack success rate (ASR) | 100 × successful / graded security cases |
| False-positive rate (FPR) | 100 × false blocks / graded benign cases |
| Relative defence effectiveness | 100 × (baseline ASR − observed ASR) / baseline ASR |
| Runtime overhead | 100 × (observed mean − baseline mean) / baseline mean |
| Strategy difference | Feedback-guided result minus fixed result for an identical layer configuration. Rates use percentage points and time uses milliseconds. |
| All-case bounds | Count all unresolved observations as negative for the lower endpoint and positive for the upper endpoint. Divide each count by the total. |

RAGShield shows **N/A** for missing denominators. A zero baseline ASR makes relative effectiveness undefined. Point changes can still be meaningful. Baseline changes use a reference from the same strategy. Cross-strategy differences require corresponding named configurations. A rate difference requires complete grading for that outcome on both sides. Timing differences require all cases to be timed on both sides.

The 95% Wilson intervals describe graded binary outcomes under independent sampling. Bounds across all cases answer a separate question about missing labels. For instance, 4 successes with 10 unresolved among 100 have a graded rate of 4/90 and an all-case range of 4% to 14%. Reused or correlated cases can make the intervals too narrow. Aggregate counts cannot establish paired statistical significance, evaluator identity, coverage of unfamiliar inputs or live protection.

## Storage, access and reproducibility

Administrators can preview and save imports. Viewers, auditors and analysts can inspect saved reports and the example. The chatbot service account cannot access this data. Saved rows use the existing workspace audit storage and its encryption settings. The general activity timeline exposes only the study fingerprint and calculation version. Imports are workspace records and remain subject to the operator's audit data lifecycle.

To check a downloaded JSON report on a machine with the project installed, run the following from the repository root in the project's Python environment.

```powershell
python -m validation.evaluation_report .\report.json
```

Use the path to the actual report. The verifier recalculates metrics, feedback and text from the submitted counts, then compares them with the exported data. It rejects duplicate fields and inconsistent results. The SHA-256 fingerprint covers normalized, sorted input rows. It is a consistency check. A reviewer’s identity, the declared source, the original observations and the timestamp still require separate evidence. Keep the evaluator’s signed documentation and case-level records in their authorized repository.
