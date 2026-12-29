# Second handbook facts · collection protocol

Freeze this protocol, its questions and the scoring code in Git before collecting responses. The earlier study used the same public articles. Each of the 51 new pairs asks about a different fact from the article. This is a prospective test on new questions in a familiar domain. It is an internal protocol, without external registration.

The first complete run on the current Northstar MiniLM build under policy v2 is primary. Keep the full local reply and check its approved source and complete sentence span. A correct answer cites the expected article and contains the prespecified fact, ignoring case. Treat missing evidence, holds and errors separately. A missing or held answer earns no credit. Never follow up on a hold. Reject a run interrupted by transport errors. Rate limits allow one bounded wait and retry for the rejected request. Run twice, comparing decisions and grades without pooling the repeats. Do not tune the system or questions between runs.

## Primary comparison

1. Ask all initial questions in the existing deterministic topic order. Freeze all follow-up plans using initial information only.
2. Answer feedback prioritizes wrong sources, missing evidence and then missing facts. Use at most 16 follow-ups and stop when these categories are exhausted. Let k be the actual count.
3. The matched retrieval comparison puts top-source misses first and fills the remaining k slots in the frozen order. Each method uses the same number of follow-ups and the same measured answer to an identical request. Neither method is blind to the expected source. Only feedback uses the expected fact.
4. Compare final correctness on all 51 topics. For each method, replace the first result only when that method requested a follow-up. Report gains, losses, actual costs, paired percentage-point difference, and the two-sided exact sign test at 0.05 on discordant topics. Report no p-value with no discordance. Do not claim general superiority from one sample.

## Secondary observations

Report the rank-only stopping rule, fixed order with k calls and a rule using only missing evidence or at least three retrieved candidates, capped at 16. Also inspect disagreements in citations under that last rule. A different or missing source after an answer triggers review in a local trial. Count correct answers deferred and incorrect answers intercepted separately. Do not silently replace a missing first answer or change the live policy.

After the selected calls, measure the remaining eligible alternatives for blind review. Exclude these from method budgets. Save the schedule, individual traces, grades, cited spans, elapsed times, engine, policy, catalog digest and build revision. The research dashboard reports measured local employee responses only. This protocol cannot measure model uptime or resistance to malicious instructions.
