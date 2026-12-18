# Retrieval screen · 18 December 2026

Eight synthetic questions share a catalog of 48 original read contracts. Each target accepts a project-local number. Either a global reference or a revision can supply it through a mapping. Candidate IDs, types and compact descriptions are identical across methods. The producer method also consumes the declared starting facts. No tool or agent executed. These are new retrieval fixtures, separate from the Day 3 model episodes.

| Method | Mean path coverage @5 | Complete @5 | Mean path coverage @10 | Complete @10 |
|---|---:|---:|---:|---:|
| BM25 | .875 | 6/8 | .875 | 6/8 |
| MiniLM cosine | .875 | 6/8 | 1 | 8/8 |
| Reciprocal rank fusion | .875 | 6/8 | 1 | 8/8 |
| Fusion with producer search | 1 | 8/8 | 1 | 8/8 |

Coverage takes the better fraction of two permitted pairs. Both producers together still cover only half a path without the read. Binary relevance for the other metrics includes all three operations. See [per-query ranks, metrics and timings](day04.json). For the issue task, fusion placed read_issue first but omitted both mappings at five. Bounded expansion promoted link_issue to second. Dense and fusion already cover every path at ten. These hand-authored templates share obvious names and favorable declarations. No independent generalization, significance or execution improvement follows.

## Measurement and replay

Local M4, Ollama 0.40.19, 384-dimensional all-minilm from the existing isolated cache, cloud disabled, USD 0. The initial default store check found no encoder. No downloads or generative episodes were needed. Cold document encoding took 607.60 ms including model load and local transport, excluding server startup. BM25 construction took 1.17 ms and dense normalization 0.40 ms. Median warm query encoding took 3.59 ms. Median ranking stages in milliseconds were 0.017 sparse, 0.786 cosine, 0.022 fusion and 0.024 expansion. Eight queries and one cold batch are insufficient for capacity planning.

Use Python 3.11 after make check. The first command needs neither Ollama nor stored vectors. It rebuilds sparse rankings and independently counts valid path components at both cutoffs from field declarations. For a fresh capture, point OLLAMA_MODELS at an existing store with the encoder digest listed in day04.json. The final command replays all rankings from local vectors without inference.

```sh
.venv/bin/python -m checks.verify_retrieval
.venv/bin/python -m research.retrieval_bench artifacts/new-retrieval
.venv/bin/python -m research.retrieval_bench artifacts/new-retrieval --verify
```

BM25 uses k1 1.2 and b 0.75. Fusion sums reciprocal ranks with offset 60. Backward search examines three anchors, three producers per fact, depth two and at most 64 candidate rules per anchor. It promotes supported chains in retrieval order. Execution still requires argument and permission checks. Defer cross-encoder work pending harder held-out examples and evidence of remaining shortlist failures. Next test discovery against actual investigation traces and incomplete declarations.
