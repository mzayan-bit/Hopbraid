"""Local encoder capture and deterministic replay of development retrieval."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from checks.ollama_local import request, server
from hopbraid.retrieval.bm25 import BM25
from hopbraid.retrieval.dense import Dense
from hopbraid.retrieval.facts import Rule
from hopbraid.retrieval.fusion import fuse
from hopbraid.retrieval.producers import expand
from research.coverage_at import evaluate
from research.search_world import QUESTIONS, catalog, known

MODEL = "all-minilm:latest"


def timed(times, name, fn, *args):
    start = perf_counter()
    value = fn(*args)
    times.setdefault(name, []).append((perf_counter() - start) * 1000)
    return value


def embed(texts):
    response = request(
        "embed", {"model": MODEL, "input": texts, "truncate": False, "keep_alive": "5m"}
    )
    vectors = response["embeddings"]
    if len(vectors) != len(texts):
        raise ValueError("incomplete embeddings")
    return vectors


def capture(folder):
    folder.mkdir(parents=True, exist_ok=False)
    snapshot = catalog()
    docs = snapshot.documents()
    times = {}
    with server():
        digest = {m["name"]: m["digest"] for m in request("tags")["models"]}[MODEL]
        doc_vectors = timed(times, "cold_documents", embed, list(docs.values()))
        queries = [timed(times, "query_encoder", embed, [q])[0] for q in QUESTIONS]
        data = {
            "snapshot": snapshot.digest,
            "model": MODEL,
            "digest": digest,
            "ollama": request("version"),
            "questions": QUESTIONS,
            "vectors": dict(zip(docs, doc_vectors, strict=True)),
            "queries": queries,
        }
    (folder / "vectors.json").write_text(json.dumps(data))
    output = rank(data, times)
    (folder / "times.json").write_text(json.dumps(times))
    (folder / "rankings.json").write_text(json.dumps(output, sort_keys=True))
    verify(folder)


def rank(data, times):
    snapshot = catalog()
    docs = snapshot.documents()
    if (
        data["snapshot"] != snapshot.digest
        or set(docs) != set(data["vectors"])
        or tuple(data["questions"]) != QUESTIONS
    ):
        raise ValueError("snapshot mismatch")
    sparse = timed(times, "sparse_index", BM25, docs)
    dense = timed(times, "dense_index", Dense, data["vectors"])
    rules = {t.capability_id: Rule.read(t) for t in snapshot.tools}
    results = []
    for i, (query, vec) in enumerate(zip(QUESTIONS, data["queries"], strict=True)):
        lex = timed(times, "bm25", sparse.rank, query)
        semantic = timed(times, "dense", dense.rank, vec)
        merged = timed(times, "fusion", fuse, lex, semantic)
        rankings = {
            name: [h.key for h in hits]
            for name, hits in (("BM25", lex), ("Dense", semantic), ("Fusion", merged))
        }
        rankings["Producers"] = timed(
            times, "producers", expand, rankings["Fusion"], rules, known(i)
        )
        methods = {}
        for name, keys in rankings.items():
            ops = [key.split("/")[-1] for key in keys]
            methods[name] = {
                "order": ops,
                "metrics": {str(k): evaluate(i, ops, k) for k in (5, 10)},
            }
        results.append({"query": query, "methods": methods})
    return results


def verify(folder):
    data = json.loads((folder / "vectors.json").read_text())
    expected = json.loads((folder / "rankings.json").read_text())
    if rank(data, {}) != expected:
        raise ValueError("ranking drift")
    print("Verified", data["snapshot"], data["digest"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    (verify if args.verify else capture)(args.path)
