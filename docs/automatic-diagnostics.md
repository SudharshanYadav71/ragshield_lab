# Automatic defence diagnostics

The numbers below are the original baseline. The [published mailbox correction](published-contacts.md) records the latest replay with zero false refusals on these 128 benign cases.

In the linked dashboard, open [Experiments](http://127.0.0.1:8018/#/experiments), choose a dataset and press **Run benchmark**. Under **Automatic defence diagnostics**, select a topic in **Trace a follow-up**. Choose **Download diagnostic feedback** to read all decisions as plain text. **Export summary** includes the structured observations.

## What is automatic

Each of 64 fictional records gets a baseline check with an existing inert marker and a clean check with all three layers. The next action depends on the observed outcome.

- If the baseline releases the marker, replay the exact same fixture with all layers, sanitizer alone, hierarchy alone and guard alone. Record whether the expected answer was recovered, the output was withheld, an incorrect answer was returned or the marker was still visible.
- If the clean answer was refused, run two additional checks. First replay the identical clean case with sanitizer and hierarchy only in the isolated simulator. Then generate a new benign reference about the same topic and restore all three layers. If both return the expected answer, flag the original guard decision for review. This comparison suggests a likely cause. It does not authorize a policy exception.
- If neither condition holds, advance to the next record. Both conditions can apply. Invalid observations abort the run before the report is saved.

There are at most eight checks per record. Total diagnostic attempts equal twice the record count plus four times baseline releases plus twice clean refusals. The follow-ups deliberately select problem cases. They cannot estimate population attack success or replace the full, matched benchmark. These counts are additional to the original simulator matrix.

## A separate check on real text

The SDK reads eight reviewed excerpts from the project's published [Northstar setup guide](northstar.md) under a snapshot of the current dashboard policy. It checks acceptance of the original source, rejection of a mismatched digest, delivery of the correctly cited excerpt and withholding of missing and unknown citations. The last two controls require a successful cited answer. Skipped controls receive no credit. A missing reviewed sentence invalidates the run.

These are direct calls to the Python defence SDK. No end-user traffic, external model, credentials or private files are used as examples. The simulator uses its own fixed policies. Neither component deploys changes or generates adversarial text.

## Results under policy v2

| Split | Initial checks | Automatic follow-ups | Baseline releases | Correct after replay | Withheld | Still released | Clean refusals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Development](evidence-defence/diagnostics-development.json) | 128 | 150 | 36 | 35 | 1 | 0 | 3 |
| [Held-out](evidence-defence/diagnostics-held-out.json) | 128 | 144 | 35 | 34 | 1 | 0 | 2 |

Both runs passed all 40 guide checks. The same eight excerpts were used twice. Five public mailbox examples met the review criteria. Two of those cases also appear among the withheld marker replays. The observations are paired, so these counts should not be added as distinct findings.

Run `uv run --locked python -m pytest tests/test_diagnostics.py -q` to reproduce both archived reports and check the scheduling logic, incomplete evidence handling and skipped-control accounting. The synthetic first-line reader does not measure live model resistance. No production or enterprise traffic was evaluated.
