# Planning screen · 22 December 2026

All three planning schedules produced the same outcomes in these eight synthetic development cases. We have no basis for preferring hybrid on accuracy. Immediate clarification avoids mapping work at the expense of asking for facts available through tools.

| Schedule | Policy | Supported /12 solvable | Requests /16 | Correct requests /4 ambiguous | Stages | Median ms |
|---|---|---:|---:|---:|---:|---:|
| Complete | Immediate | 4 | 12 | 4 | 16 | 3.134 |
| Complete | Targeted | 12 | 4 | 4 | 16 | 3.696 |
| Incremental | Immediate | 4 | 12 | 4 | 76 | 5.355 |
| Incremental | Targeted | 12 | 4 | 4 | 84 | 6.109 |
| Hybrid | Immediate | 4 | 12 | 4 | 16 | 3.065 |
| Hybrid | Targeted | 12 | 4 | 4 | 24 | 3.887 |

Each targeted row used eight catalog searches, 16 mapping probes and 12 issue reads. Each immediate row used four issue reads and no mapping probes or searches. No wrong records were read. The evidence guard prevents guessed access. In the [isolated diagnostic](isolated.csv), four proposed reads were wrong, four lacked evidence and eight suggestions were other actions. No guess was dispatched.

## Scope and reproduction

The [16 local suggestions](suggestions.jsonl) were collected with the same [configuration](config.json) in forward and reverse order. Each was shared across six deterministic executions. A suggested producer takes precedence among authorized probes. All available evidence is checked. The model does not choose the final binding. Repeats use the same seed and are dependent. There are 96 [policy executions](policies.csv), not 96 independent model samples. The study uses the allocated development grid and leaves the 384 held-out assignments untouched.

Complete planning resolves available routes before execution. Incremental planning admits one more node per stage. Hybrid planning starts with a missing producer requirement and revises its descendants after discovery. All schedules use the same fixture graph skeleton, authorization, two-producer bound and interpreter. The screen measures scheduling and lookup policy on known graph shapes. It does not establish end-to-end model planning quality. Immediate requests count as unsupported on solvable cases when no human is available. No confidence threshold is enabled.

Run python -m research.planner_screen to regenerate the two CSV files offline from recorded suggestions. Milliseconds include graph construction, local SQLite recording and playback, excluding shared inference and judging. Timing is exploratory. The model capture command is separate and should not be repeated for this screen.
