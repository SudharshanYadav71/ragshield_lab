# Automatic follow-ups and protected OpenRouter requests

Open **Experiments** in the [linked workspace](northstar.md). The two actions are separate. The first stays local. Only the second can call the free provider. Both need administrator access. Neither changes a policy, replays an employee message, or accepts a custom destination or prompt.

## Run automatic follow-ups

Choose a follow-up limit from 0 to 24, then select **Run automatic follow-ups**. Zero gives the first-pass baseline. Northstar grades the expected answer and citation and reports whether the expected article ranked first. The controller asks one approved short question per topic. Then it chooses each next step from results received so far.

- A verified answer ends that topic. A withheld answer stops for review.
- A wrong or missing source normally triggers a topic hint. A wrong fact or a correct first-ranked article with an unverified answer triggers the complete question.
- An unsuccessful hint can lead to the complete question. No topic repeats a wording. The scheduler gives other unresolved topics a first clarification before spending a second. Within a round it prioritizes incorrect facts, then wrong citations, then missing answers, with topic ID breaking ties.
- The run ends when all topics verify, no permitted follow-ups remain, or the budget runs out. **Why each topic needed attention** shows the observed sequence. **Explanation** downloads plain text. **Evidence** contains the grades, order and trace identifiers.

For example, an employee asking which assistants they can use at work can get the wrong source. The approved hint adds the topic “Approved AI tools”. A correct fact and citation then finish that topic. The system never turns a withheld reply into a series of reworded attempts.

### Measurements

The [first run](evidence-defence/online-handbook-v1.json) and [repeat](evidence-defence/online-handbook-v1-repeat.json) used the same 48 public topics under v2 with MiniLM. Both verified 34 initially and recovered 14 in 14 extra requests, for 62 actual requests per run. All observed grades and first-ranked source flags matched the separately collected [144-observation reference](evidence-defence/online-reference-v1.json) on the same Northstar revision.

| Maximum extra requests | Topics verified in offline replay |
| ---: | ---: |
| 0 | 34 |
| 4 | 38 |
| 8 | 42 |
| 12 | 46 |
| 16 | 48 |
| 24 | 48 |

These rows truncate the recorded decisions at different budgets. They are not independent trials. Verification rate is the number of topics whose final answer has the expected fact and citation divided by 48. Recovery counts initially unsuccessful topics that end verified. The full reference also collects unused wordings for comparison, so the difference in request counts is a difference in work performed. Retrieval alone matched the final feedback result on this set. The full question first also verified all topics. The evidence does not show superiority or generalization to unknown topics.

## Check protected OpenRouter request

This action runs a fixed leave question locally through the linked application. The SDK handles an inert role label, a role-restricted document and a document with an incorrect integrity digest alongside the approved leave article. Northstar checks each decision, the exact remaining article, the trusted instructions and the serialized question and references before generation. The model receives only the approved question and article with the normal trusted instructions and sentence numbering.

Only a verified local result permits the second step. That step repeats the checks in the strict OpenRouter path, with no local fallback. The output guard must evaluate the resulting excerpt under the same policy. RAGShield checks the trace, policy, application revision and callback order. Missing evidence or a provider interruption cannot count as a live pass.

| Recorded run | Free route returned | Local / remote elapsed | Result |
| --- | --- | ---: | --- |
| [December 22](evidence-defence/containment-v1.json) | nvidia/nemotron-3-ultra-550b-a55b:free | 560 / 4,051 ms | Both verified |
| [December 27](evidence-defence/containment-v1-repeat.json) | liquid/lfm-3-1.7b:free | 514 / 5,657 ms | Both verified |

Times cover each linked request, including the guard callbacks. These two observations use one synthetic question. They verify exclusion before generation and correct handling of a permitted answer. They cannot establish live model resistance to malicious instructions, availability, or a detection rate. The controller selects approved clarifications and does not generate adversarial inputs. Human evaluation and enterprise traffic remain separate.

### Reproduction

From an installed RAGShield checkout run `uv run --locked python -m validation.online`. This checks report fingerprints, duplicate traces, the decision sequence and stopping rules, matching revisions and the reference grades. It cannot authenticate the provider independently. For a new run use the two dashboard controls. Wait at least a minute between successive local studies to avoid overlapping the study rate limit. A custom deployment changing the SDK's trusted instructions must update the Northstar contract and revalidate before enabling external generation.
