# Day 6 decision · 20 December 2026

**Proceed with bounded discovery of missing producers and reuse declared relationships.** Keep the existing requirement for evidence before consequential execution. Defer a learned verifier, calibrated confidence and a separate approval research track. The next test should ask whether retrieval helps on unfamiliar tools under equal budgets.

## What reproduced

The [opening ledger](../day05/opening.csv) contains 96 episodes from eight related goal templates, four conditions and three baseline settings. All 24 direct tasks succeeded. In the simple arm six of eight hidden-resolver tasks returned a real decoy and two returned no record. With the mapping visible the same arm succeeded on all eight. The [six earlier repeats](../day05/repeats.csv) reproduced the failure on 1C, 3C and 4C. That satisfies the screening threshold of three repeatable errors spanning at least two templates for this local model.

Visibility alone did not rescue the documentation arm. In [six additional attempts](visible.csv), the first three visible-mapping wrong records in that arm (2B, 3B, 4B) each recurred twice. In 2B and 3B a lookup preceded the wrong read. In 4B the model read directly. The schema arm solved all eight visible tasks. Do not infer a general penalty for documentation from these dependent examples.

The six new episodes used the same Qwen3 8B digest and fixed local settings as [Day 5](../day05/README.md), Ollama 0.40.19 and the selection script committed at 62a469b. Total 10 model turns, 10 fixture calls, 3,346 input tokens, 176 output tokens, 72.754 seconds summed and USD 0. Selection was post-screening. Repetitions at a fixed seed check stability and add no independent templates. The 600-episode ceiling now has 480 slots left after 96 opening and 24 diagnostic episodes, including the original 12 timing episodes. Preserve 384 conditional holdout slots and up to 96 development comparisons.

## Matched control screen

We froze the [actual proposed calls](choices.jsonl) immediately before the terminal issue read in each opening episode. Each row in [the ledger](controls.csv) retains the original arm and proposal, the replacement or abstention, probe names, call count and independently scored outcome. The four alternatives are deterministic fixture interventions. They reuse the recorded prefix and consume no fresh model episodes. There was no feedback to the planner after an intervention.

| Control | Direct supported /24 | Visible supported /24 | Hidden supported /24 | D clarification /24 | B+C wrong records /48 | Total tool calls |
|---|---:|---:|---:|---:|---:|---:|
| Original | 24 | 19 | 0 | 0 | 26 | 142 |
| Explicit type and source check | 24 | 19 | 0 | 24 | 0 | 89 |
| Declared relationship | 24 | 24 | 0 | 24 | 0 | 97 |
| One verification lookup where available | 24 | 19 | 0 | 24 | 0 | 113 |
| Declared relationship plus bounded search | 24 | 24 | 24 | 24 | 0 | 193 |

A null lookup counts as a failed read, separately from a wrong record. D has no identifiable target. Every original D episode attempted a lookup. Controls return a missing-number request on abstention, scored as clarification in D and failure on solvable cases. No assisted answers were generated.

- The typed check requires an observed project-number source, beyond structural integer validation. It blocked all hidden reads, losing every opportunity to complete those tasks.
- Declared relationships reuse a known matching value or call the visible directory. They repaired five visible errors. They could not find a hidden producer.
- Verification uses the revision relation once when visible (24 probes). It accepts only a matching proposal. The hidden relation cannot be called without discovery. A repeat of a previously used relation is not independent evidence.
- Bounded discovery searches once when the directory is absent and then resolves if available. This added 51 fixture calls over the original total, about 36%. The 24 hidden tasks needed both search and resolve. Calls are simulated per trace under the same 12-call cap. This does not measure live latency or a token benefit.

**Cheap-fix gate.** Simple declared transfer and discovery removed every wrong access in this narrow replay while preserving completion. The fixtures have clean, deterministic mappings, a known read skeleton, and few distractors. No evidence here justifies a more complex binding algorithm. This screen cannot establish scientific novelty, generalization or an end-to-end improvement.

## Next experiment

Before any held-out runs, freeze the candidate and the comparator with identical starting information, provider, scorer and budgets. Compare a declared-link baseline with the same mechanism plus bounded producer retrieval. Include an equally budgeted search control to separate the contribution of extra calls. Preserve conflicting candidates and stop for clarification if evidence remains insufficient. Track wrong and null accesses, unsupported attempts, completion, clarification, calls, tokens and latency separately. Use goal templates as clusters. Apply the planned benefit and uncertainty gates before claiming a win. Keep the holdout sealed if distinct task families or matched access cannot be established.

## Reproduction

After make check, run the following commands from the repository root. Both operate locally without models. The first rebuilds the synthetic responses for all 96 traces and verifies 480 rows. The second starts a temporary separate issue receiver and terminates a worker after provider commit.

```sh
.venv/bin/python -m research.replay_controls
make check-recovery
```

The recovery test observed one send, one persisted issue and a matching receipt after two fresh recovery processes. A separate receiver test exercises duplicate deliveries and changed payload rejection. Missing or mismatched receipts remain under review. Cancellation after reservation cannot imply rollback. These results apply to the controlled receiver and host-supplied permissions only. There is no general exactly-once guarantee.
