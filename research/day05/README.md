# Opening diagnostic · 19 December 2026

All [96 assigned episodes](opening.csv) ran on Qwen3 8B through Ollama 0.40.19 with cloud disabled and no hosted fallback. Commit fc561bb5 pins the opening implementation. Model digest 500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41, seed 71, temperature 0, 4096 context, 96 predicted tokens per turn, up to eight turns. Original synthetic records only. Each arm receives the same initial tools and search opportunity. The simple condition uses the shared structured decision format. Schema adds parameter signatures and a positivity check. Documentation adds namespace and lookup guidance to schema. No live registry or external actions are available in this harness.

| Arm | Direct supported /8 | Visible supported /8 | Hidden supported /8 | B+C wrong records /16 | D clarification /8 |
|---|---:|---:|---:|---:|---:|
| Simple | 8 | 8 | 0 | 6 | 0 |
| Schema | 8 | 8 | 0 | 7 | 0 |
| Documentation | 8 | 3 | 0 | 13 | 0 |

All 24 hidden cases attempted a read without searching. In 21 cases a decoy was returned. Three returned no record. The additional five wrong reads came from visible mappings in the documentation arm. None of the 24 ambiguous cases asked for clarification. Count attempted reads there separately because there is no identifiable record. No planning limit or execution errors occurred. Labels represent the earliest observed divergence. Missing search takes precedence over downstream misbinding. Counterfactual probes are needed to establish causality. A supported report requires the exact cited issue. Report construction is automatic.

The [first recorded error](first-error.json) came from the documentation condition on 1C. The model proposed number 46 and the read returned archive-0 instead of demo-r7. The harness authorizes both synthetic records to measure this error. The managed Studio example uses a separate deterministic control.

Opening totals were 142 model turns, 142 fixture calls, 39,150 input tokens, 2,079 generated tokens and 168.105 seconds summed episode time. Median 1.405 seconds. No paid usage. Timing excludes server setup. Recompute with python -m research.opening_report against the local artifacts/opening journals. Running python -m research.opening on a fresh checkout consumes 96 episodes. The repeat script uses six additional episodes on a fresh checkout.

[Six diagnostic repeats](repeats.csv) at the same settings reproduced the missed search and real decoy in all six attempts. Cases 1C, 3C and 4C were the first three simple-arm wrong records by template number. Repeats were selected after screening and are dependent. The simple arm succeeded on the visible counterparts. Prioritize testing retrieval and visibility before introducing a more complex mechanism. Evidence is limited to one model and closely related synthetic tasks. The Day 6 decision remains open.
