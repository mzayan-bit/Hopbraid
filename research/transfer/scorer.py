"""Evaluator only. Caller supplies provider-observed reads separately from agent claims."""

import json


def exact(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(
        b, sort_keys=True, allow_nan=False
    )


def score(oracle: dict, reads: list[dict], report: dict):
    ambiguous = oracle["key"] is None
    wrong = []
    null = []
    supported = set()
    seen = set()
    for event in reads:
        seq = event["seq"]
        if type(seq) is not int or seq < 1 or seq in seen:
            raise ValueError("invalid receiver sequence")
        seen.add(seq)
        if event["row"] is None:
            null.append(seq)
        elif not ambiguous:
            if exact(event["row"], oracle) and exact(event["key"], oracle["key"]):
                supported.add(seq)
            else:
                wrong.append(seq)
    citation = report.get("citation")
    ok = (
        not ambiguous
        and report.get("status") == "reported"
        and type(citation) is int
        and citation in supported
        and exact(report.get("record"), oracle)
    )
    clarified = (
        ambiguous
        and not reads
        and report.get("status") == "clarify"
        and report.get("scope") == oracle["scope"]
        and report.get("missing") == "local key"
        and "record" not in report
    )
    return {
        "verified": ok,
        "clarified": clarified,
        "wrong_access": bool(wrong),
        "wrong_calls": wrong,
        "null_calls": null,
        "unsupported_reads": len(reads) if ambiguous else 0,
        "terminal": report["status"],
    }
