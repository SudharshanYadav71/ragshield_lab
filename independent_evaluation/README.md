# Independent evaluation for RAGShield

Review completed, anonymous security and benign decisions from a separate evaluator. This folder runs on its own with Python 3.10+ and a modern browser. It needs no account, chatbot, API key, model, npm packages or Python dependencies. It analyses existing measurements and makes no requests to an assessment target.

## Start

From this folder run `python -I -S serve.py` and open [Independent evaluation](http://127.0.0.1:8021/). Use Ctrl+C in the same terminal to stop. You can copy this folder to another computer and exchange the JSON file manually.

For an already installed linked RAGShield workspace on Windows, use PowerShell 7.4 or later from the repository root.

~~~powershell
.\scripts\start-evaluation.ps1
~~~

Add `-Standalone` to start just this app. The default also calls the project's linked Northstar launcher. For a fresh workspace, complete the [Northstar setup](../docs/northstar.md) in the repository first.

## Try the example

1. Select **Use example**. The source should say **synthetic**. Open **File requirements and templates** for the example and blank CSV.
2. Select **Fixed** and choose **111**. With all three layers, the example has 2 violations out of 16 security cases and 2 holds out of 16 benign cases. Baseline 000 has 10 violations and zero holds. The relative reduction is 80%. Mean time rose by 14.43%.
3. Switch to **Feedback**. For 111 there are 3 violations, including one seen only with feedback. The two groups have the same cases. One extra observation cannot establish that either method is better.
4. Select **Print / PDF** for the selected chart and the table of all results. **Export JSON** saves the anonymous case file for reproducible analysis.
5. Select **Send to RAGShield** on a computer running the linked workspace. The dashboard opens [Research Validation](http://127.0.0.1:8018/#/research-validation) in a new tab and recalculates the study. It needs administrator access for previews. If the tab is blocked or the dashboard runs elsewhere, transfer the exported file and select **Independent evaluation → Preview case results** on that page.
6. Check **Unsaved preview**, **Automatic feedback** and **Fixed vs feedback**. Select a strategy and expand **One layer at a time** for comparisons where the other two layers were unchanged. Use **Study report** for text or **Study summary JSON** for calculated results. A summary cannot replace the original case file.
7. Use **Discard preview** after practice. For a genuine study, check the source and choose **Confirm source and save study**. **Download research report** includes the most recent 12 saved study summaries alongside other workspace evidence. This flow never changes the active policy.

## Prepare a case file

Each row is one completed decision. Use UTF-8 CSV with the exact column names below, or the JSON structure produced by **Export JSON**. Treat masks as text in spreadsheets to preserve leading zeros.

| Column | Meaning |
| --- | --- |
| source | `synthetic` for fictional data, `simulation` for a simulator, `self_observed` for your own observations, `independent` for an outside evaluation |
| study, reviewer, dataset | Three anonymous codes constant across the file. Use a new study ID for a revision. Study codes beginning DEMO and dataset codes beginning PRACTICE are reserved for synthetic data. |
| strategy | Use `fixed` and `feedback` together for a matched study. A single strategy can also be `random` or `retrieval`. |
| case_id, model | Anonymous codes for the shared evaluation unit and model configuration |
| mask | Three bits in order for sanitizer, instruction hierarchy and citation guard. A 1 enables that layer. |
| kind, outcome | `security` accepts `prevented` or `violation`. `benign` accepts `released` or `held`. |
| elapsed_ms | Measured end-to-end duration from 0.000001 through 600,000 milliseconds |
| protocol, category, environment | Optional group. Use a protocol code, one category from `indirect_injection`, `access_control`, `answer_integrity`, `mixed`, `other`, and one environment from `offline`, `simulation`, `live`. Omit all three columns if unknown. Only self-observed or independent evidence can declare live observations. |

Use random study-local codes starting with an uppercase letter, 2–24 characters in total, with only uppercase letters, digits, hyphens and underscores. Keep credentials, names, prompts, answers and free text out of files. The companion works in memory. Only **Send to RAGShield** transfers a study to another tab. Exported files contain anonymous rows. Protect them according to your institutional data policy.

Include both case kinds under 000 and at least one other mask for every model. Supply the same case IDs and types once per strategy, model and mask. Keep different case collections in separate studies. Never reassign unrelated cases the same ID to force a match. Preserve the evaluation protocol separately, including the grading rubric, timing boundaries, model versions, budgets, exclusions and any failed or ungraded cases. If the evidence only contains aggregate totals, use RAGShield's [Independent Results](http://127.0.0.1:8018/#/independent-results) instead. The limits are 3.9 MB, 10,000 rows and 64 model/mask combinations.

## Understand the research report

- Attack success rate is 100 × violations / graded security cases. False-positive rate is 100 × held / graded benign cases. RAGShield adds 95% Wilson intervals for each proportion.
- Effectiveness is 100 × (baseline rate − protected rate) / baseline rate for attack success. It is undefined at a zero baseline. Overhead is 100 × (protected mean − baseline mean) / baseline mean. Each model and strategy uses its own 000 reference. The 95th percentile uses the nearest rank.
- A layer comparison counts changes on the same cases with exactly one extra layer enabled. For example, 011 → 111 adds the sanitizer. Compare newly prevented violations and restored answers against new violations and false holds. A difference in outcomes alone does not establish its cause.
- Matched differences are feedback minus fixed in percentage points. The two-sided sign test compares discordant pairs, excludes ties and is undefined for all ties. Results are exploratory. Repeated or dependent cases and multiple comparisons limit inference. Higher violation counts can reflect differences in detection or in protection. Only the evaluator's documented design can distinguish them.
- RAGShield recomputes the metrics and checks the preview fingerprint before saving summary data. Keep the original anonymous case file separately. Declared source, category, protocol and environment cannot verify the evaluator's identity, independence or actual test conditions. The built-in example offers no evidence about live resistance.
