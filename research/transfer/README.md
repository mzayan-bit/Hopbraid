# Transfer study reproduction

Read [the frozen protocol](PROTOCOL.md) before interpretation. See the public pilot file for redacted terminal records with call names, cluster, condition, arm, token counts, timing and private evidence digests. The digest is a checksum of a local serialized observation. It cannot certify a model response without the original record.

- On any checkout with the core environment installed, run `.venv/bin/python -m checks.verify_pilot` to check paired counts, whole-cluster intervals and usage from the redacted records.
- On the original study machine, run `.venv/bin/python -m research.transfer.freeze` to verify the split and implementation, then `.venv/bin/python -m research.transfer.report` to rebuild the public data. This replays every valid query through the frozen receiver, checks the recorded response and tool sequence, and separately simulates catalog outages on the hidden subset. It makes no inference calls.
- The operator-only runner is `research.transfer.run`. It requires the private frozen bundle and pinned provider. It commits a start marker before each generation and never repeats an assigned cell. Never remove its database to repair a missing outcome.

## Reading the estimates

The first endpoint is the reduction in observed wrong-record access on B and C, lexical minus producer. Other differences are producer minus lexical. Results use the original assigned denominators. Failed and interrupted rows earn no completion or clarification credit. Unknown reads have no observed wrong event. The sensitivity section excludes both arms of each pair with a failed or interrupted observation. Timings are wall seconds per attempt, excluding server setup and judging. Reported tokens exclude attempts with unavailable usage. Missing or invalid response bodies are not reconstructed.

The Research Laboratory lists the condition, arm, paired attempt ID and action sequence behind each result. Families and dependency shapes can be inspected separately. With two families, leaving one out gives exactly the other family's estimate. Even when a resampled interval is narrow, related templates and repeated seeds limit the scope of inference.

## Results · 23 December 2026

All 384 assignments have a terminal record. There were 371 valid responses, 12 structured response validation failures and one interruption (attempt 119, before a response was saved). The interrupted trial has unknown latency and usage. It was not retried. Local Ollama ran the frozen Qwen3 8B model at zero API cost. No additional model was authorized for this split.

| Endpoint | Lexical | Producer | Paired difference in percentage points | Cluster interval |
|---|---:|---:|---:|---:|
| Observed wrong records in B and C | 0/96 | 0/96 | 0 | 0 to 0 |
| Verified hidden completions | 46/48 | 46/48 | 0 | 0 to 0 |
| Verified solvable completions | 140/144 | 140/144 | 0 | 0 to 0 |
| Correct clarifications | 46/48 | 45/48 | −2.08 | −6.25 to 0 |

There were no discordant completions in either family. The only discordant clarification favored lexical search. Removing seven pairs affected by failed or interrupted responses gave 140/140 solvable completions and 45/45 clarifications in both arms. The lexical and producer medians were 1.183 and 1.187 seconds over 192 and 191 timed observations. Both used a median 101 reported tokens. No extra inference was used for controlled outages. All 92 eligible hidden-query outage replays stopped without reading a record.

The primary benefit gate failed. The guarded read path left little room to reduce wrong accesses. No observed discordance produces a degenerate empirical bootstrap interval and cannot rule out differences in future deployments. Keep lexical retrieval as the simpler comparator. Test harder distractors and independent contracts on a new split before claiming a producer-search benefit. Do not tune against these records.

## Portable public evidence

Run `.venv/bin/python -m research.transfer.export artifacts/pilot.zip` with a new output path. The archive is deterministic and contains exactly six files. It includes the pinned public results, study manifest, protocol, CSV estimates, instructions and the shared arithmetic in a standard-library verifier. Compare the archive with a locally built copy from the reviewed commit before running any extracted code.

In a fresh directory containing those extracted files, run `python3 -I -S verify.py > reproduced.csv` using Python 3.11 and compare with `cmp estimates.csv reproduced.csv`. The check recomputes all published estimates and usage from redacted rows. No private state, API or model is needed. The checksum pins the published evidence, so a changed input requires a separate study and export. Reproduction checks arithmetic only. It cannot independently verify the private observations or establish scientific novelty.

## Failure review · 26 December 2026

The only discordant clarification pair was #119 and #120. The producer assignment stopped before a response was saved, and the lexical assignment asked for clarification. This pair accounts for the entire −2.08 percentage point difference on D. It does not show that the two methods made different semantic decisions on the same evidence.

All 12 validation failures were consecutive attempts #179–190 on calendar template 11 (zero-based cluster 10, chained dependencies). Both arms failed on both repeats of B, C and D. Every failure logged 96 output tokens, the configured limit. No other timed row reached 96. On the same template the four A attempts returned reports after 29 output tokens each. The evidence does not establish whether truncation caused the invalid responses. Template, prompt and assignment order are confounded here.

Keep all assigned attempts in the main estimates. The paired sensitivity analysis removes seven pairs, leaving 140/140 solvable completions and 45/45 clarifications in both arms. Excluding an entire set of hard conditions can make these rates optimistic. To test the token-limit hypothesis, use new templates with randomized output caps and fixed models, preserve termination metadata and score schema validity separately from retrieval. Do not rerun this split to select a cap.

Open **Study exceptions** in Research Laboratory to inspect each row. With the full population selected, the contrast panel reports both assigned and complete-pair estimates.
