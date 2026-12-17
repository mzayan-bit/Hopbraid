# Development timing block · 17 December 2026

[Per-episode measurements](day03.csv) cover the first three synthetic goals in rotating condition order. These are three related templates sharing one service. They cannot establish generalization. A uses project numbers, B exposes a mapping, C requires catalog search and D lacks a mapping. Search is a fixed catalog expansion. No ranking algorithm was under test.

## What happened

The deterministic controls returned 24 supported records and eight clarification requests. Independent tests also exercised both mapping routes, a plausible foreign record and a mutated report. Run `make check` to reproduce these controls and the zero-dispatch replay and approval restore checks.

Qwen produced supported records in 3/3 A, 1/3 B and 0/3 C episodes. It used unnecessary mapping calls in every A. In 1B and 3B it repeated resolve until the eight-turn limit. It never searched in C or D. All six ended in a clarification request, appropriate only for the three D cases. The guard denied 28 read proposals before dispatch. There were zero executed wrong reads by construction. A matching final record cannot demonstrate that the model understands namespaces. The runtime supplies the source arguments, enforces proof of binding and renders the report.

Use these failures to compare explicit producer retrieval against model-initiated search on matched catalogs. Keep proposed and executed errors separate. The wrong-record research gate remains open. This guarded development pilot cannot validate the unguarded baseline or show a method improvement.

## Accounting

- Apple M4, 16 GB. Dedicated loopback Ollama 0.40.19, cloud disabled, qwen3:8b digest 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41. Seed 71, temperature 0, thinking disabled, context 4096, maximum 96 generated tokens per turn. Synthetic inputs only. No paid inference or hosted fallback.
- 62 turns, 16,044 reported prompt tokens, 950 generated tokens, USD 0. Total 68.901 s, mean 5.742 s, median 5.767 s, maximum 8.878 s. Includes local model loading and SQLite writes. Excludes server startup, memory sampling and judging. Two server starts at 1A and 1D.
- Median post-episode server and direct-child RSS sum 5,854,416 KiB over 11 samples. This snapshot can double-count shared memory and misses peaks. Scoring originally failed on the denied proposal in 1C after execution. Recovered its 3.314 s from first and last event timestamps. Memory unavailable. The remaining nine episodes ran after fixing scoring and ledger ordering. No generation was repeated.
- Charge 12 against the 24 diagnostic slots. Remaining ceiling 588 episodes including 96 opening, 384 conditional confirmatory, 96 development and 12 diagnostic. At this mean, 600 episodes take about 0.96 serial hours. Retain the ceiling and remeasure with larger contexts and real retrieval. Reduce secondary comparisons symmetrically if mean latency exceeds 108 seconds at this volume.

## Replication

With the pinned model installed and port 19483 free, a fresh block consumes 12 episodes. Run only against an allocated budget.

```sh
.venv/bin/python -m research.timing artifacts/new-block
.venv/bin/python -m research.timing_report artifacts/new-block
```

Keep raw SQLite files local. For an interrupted scorer with a completed trace but missing ledger entry, record the known run-to-case mapping in recovery.json inside the affected directory. Use the original execution order because C and D have identical briefs. Resume in a new directory with --skip equal to completed episodes and pass both directories in order to timing_report. The report requires all twelve unique cases. The public CSV includes no raw prompts or machine paths.
