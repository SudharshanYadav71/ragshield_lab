---
name: ragshield-verify
description: Check RAGShield feedback, defence approval, evaluation imports and dashboard changes locally. Use when asked for RAGShield regression checks or to compare both Northstar question wordings with the saved evidence.
license: MIT
---

# Verify a RAGShield change

Adapted from ECC at [d2ea884e813a](https://github.com/affaan-m/ECC/tree/d2ea884e813acaef74362f09a53f4a5d6626ecdd/skills), specifically [verification-loop](https://github.com/affaan-m/ECC/blob/d2ea884e813acaef74362f09a53f4a5d6626ecdd/skills/verification-loop/SKILL.md) and [eval-harness](https://github.com/affaan-m/ECC/blob/d2ea884e813acaef74362f09a53f4a5d6626ecdd/skills/eval-harness/SKILL.md). See [the MIT notice](LICENSE.txt).

1. Identify the behavior being changed and a regression that must remain fixed. Use a synthetic example, such as a documented benefit versus a benefit with no supporting article. Record the expected answer, citation and review decision before changing the code.
2. Check the affected files and their existing tests. Add a focused failing test for the new behavior when appropriate. Preserve unrelated work, evidence and approval history.
3. From the RAGShield root, run `python -m validation.ecc_verify` with the project's installed Python environment. On Windows use `.\.venv\Scripts\python.exe`. If the companion checkout is elsewhere, pass `--northstar PATH`. The command uses installed tools and a temporary dashboard build. Do not install global hooks or send data to a provider for this check.
4. Inspect the stage that failed. A missing handbook or failed archive check leaves the research evidence unverified. Keep the reference data unchanged. Review the targeted changes and run relevant additional tests outside this focused set.
5. Report the current code and archived evidence separately. Include failed or skipped checks, the number of topics that work in both wordings and which review events were missing or unexpected. No fresh employee queries, live model results or deployment checks are implied. Keep trial approval and activation with the administrator.
