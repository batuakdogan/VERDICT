"""Pure scoring. Null means the metric has no denominator."""
from math import ceil

ALERTS = {"VIOLATION", "MISSING_CLAUSE"}


def ratio(n, d):
    return n / d if d else None


def metrics(rows):
    binary = [r for r in rows if r["expected"] in ALERTS | {"COMPLIANT"}]
    pos = sum(r["expected"] in ALERTS for r in binary)
    neg = len(binary) - pos
    tp = sum(r["expected"] in ALERTS and r["prediction"] in ALERTS for r in binary)
    fp = sum(r["expected"] == "COMPLIANT" and r["prediction"] in ALERTS for r in binary)
    fn = pos - tp
    cites = [r for r in rows if r["expected_evidence"]]
    return {
        "cases": len(rows), "tp": tp, "fp": fp, "tn": neg - fp, "fn": fn,
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, pos),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        "false_positive_rate": ratio(fp, neg), "false_negative_rate": ratio(fn, pos),
        "classification_accuracy": ratio(sum(r["prediction"] == r["expected"] for r in rows), len(rows)),
        "coverage": ratio(sum(r["prediction"] in ALERTS | {"COMPLIANT"} for r in binary), len(binary)),
        "citation_cases": len(cites),
        "citation_match_rate": ratio(sum(r["exact"] for r in cites), len(cites)),
        "expected_evidence_match_rate": ratio(sum(r["evidence_match"] for r in cites), len(cites)),
        "passed": sum(r["passed"] for r in rows),
        "failures": sum(bool(r["error"]) for r in rows),
    }


def summarize(rows):
    model = [r for r in rows if r["model_requested"]]
    costs = [r["estimated_micro_usd"] for r in model if r["estimated_micro_usd"] is not None]
    latencies = [r["latency_ms"] for r in model if r["latency_ms"] is not None]
    return {
        "pipeline": metrics(rows),
        "deterministic_policy": metrics([r for r in rows if r["rule"] in ("payment", "termination")]),
        "interpretation_pipeline": metrics([r for r in rows if r["rule"] not in ("payment", "termination")]),
        "model_cases": len(model),
        "raw_model_fact_accuracy": ratio(sum(r["model_match"] for r in model), len(model)),
        "structured_output_validity": ratio(sum(r["valid"] for r in model), len(model)),
        "semantic_support": {"human_ratings": 0, "rate": None},
        "known_micro_usd": sum(costs), "unknown_cost_cases": len(model) - len(costs),
        "retry_cases": sum(r["attempts"] > 1 for r in model),
        "p95_inference_ms": sorted(latencies)[ceil(0.95 * len(latencies)) - 1] if latencies else None,
        "released_micro_usd": sum(r.get("released_micro_usd", 0) for r in model),
        "mean_inference_ms": ratio(sum(latencies), len(latencies)),
        "input_tokens_known": sum(r["input_tokens"] or 0 for r in model),
        "output_tokens_known": sum(r["output_tokens"] or 0 for r in model),
    }


def delta(a, b):
    return None if a is None or b is None else b - a


def compare(left, right):
    if left.keys() != right.keys():
        raise ValueError("Case sets differ")
    results = []
    for key, a in left.items():
        b = right[key]
        outcome = ("unchanged_pass" if a["passed"] else "unchanged_fail")
        if a["passed"] != b["passed"]:
            outcome = "regression" if a["passed"] else "improvement"
        results.append({
            "id": key, "outcome": outcome,
            "prediction_changed": a["prediction"] != b["prediction"],
            "evidence_changed": a["evidence"] != b["evidence"] or a.get("references") != b.get("references"),
            "model_output_changed": a.get("model_output") != b.get("model_output"),
            "cost_delta_micro_usd": delta(a["estimated_micro_usd"], b["estimated_micro_usd"]),
            "latency_delta_ms": delta(a["latency_ms"], b["latency_ms"]),
            "before": a, "after": b,
        })
    return results
