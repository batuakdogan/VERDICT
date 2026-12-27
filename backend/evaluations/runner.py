import hashlib
import time
from collections import Counter
from importlib.metadata import version as package_version
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from reviews import engine, policies, provider
from reviews.limits import reconcile, reserve_budget

from . import dataset, scoring
from .models import CaseResult, EvaluationRun, EvidenceRating


def estimate(cases):
    n = sum(c["rule"] in engine.VALUES for c in cases)
    priced = settings.REVIEW_INPUT_RATE > 0 and settings.REVIEW_OUTPUT_RATE > 0
    return {"calls": n, "input_limit": provider.INPUT_LIMIT, "output_limit": provider.OUTPUT_LIMIT,
            "pricing": "configured" if priced else "unconfigured",
            "illustrative_micro_usd": None if priced else n * provider.ATTEMPTS * (
                (provider.INPUT_LIMIT * 250000 + provider.OUTPUT_LIMIT * 1500000 + 999999) // 1000000),
            "max_attempts": n * provider.ATTEMPTS,
            "input_rate": settings.REVIEW_INPUT_RATE, "output_rate": settings.REVIEW_OUTPUT_RATE,
            "maximum_micro_usd": n * provider.ATTEMPTS * provider.cost(
                provider.INPUT_LIMIT, provider.OUTPUT_LIMIT) if priced else None}


def configuration(name, cases, prompt, live):
    text = provider.PROMPTS[prompt]
    return {
        "dataset": name, "dataset_version": policies.version(cases), "manifest": cases,
        "policies": {c["policy"]: policies.snapshot(c["policy"]) for c in cases},
        "mode": "live" if live else "offline", "prompt": prompt, "template": text,
        "prompt_hash": hashlib.sha256(text.encode()).hexdigest(),
        "model": settings.GEMINI_GENERATION_MODEL if live else "rules-v1",
        "temperature": 0, "schema": provider.Analysis.model_json_schema(),
        "max_output": provider.OUTPUT_LIMIT, "input_limit": provider.INPUT_LIMIT,
        "timeout_ms": 12000, "sdk": package_version("google-genai"),
        "source_hashes": {m.__name__: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
                          for m in (engine, policies, scoring, provider)},
        "runner_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "pending": sum(c["review_status"] != "verified" for c in cases),
        "live_projection": estimate(cases),
    }


def evaluate_case(case, config):
    topic = case["rule"]
    requested = config["mode"] == "live" and topic in engine.VALUES
    row = {
        "rule": topic, "expected": case["expected_status"], "expected_evidence": case["expected_evidence"],
        "expected_severity": case["severity"], "prediction": None, "evidence": [],
        "model_requested": requested, "valid": None, "model_match": None, "model_output": None,
        "exact": False, "evidence_match": False, "passed": False, "error": None,
        "input_tokens": None, "output_tokens": None, "estimated_micro_usd": None if requested else 0,
        "latency_ms": None, "attempts": 0,
    }
    passages = {i: {"position": i, "quote": text} for i, text in enumerate(case["passages"], 1)}
    analysis = None
    if requested:
        row.update(valid=False, model_match=False)
        prompt, payload, _ = provider.request_data(passages, config["prompt"])
        if len((prompt + payload).encode()) + 2048 > provider.INPUT_LIMIT:
            return {**row, "error": "input_limit"}
        try:
            analysis, stats = provider.generator().generate(prompt, payload)
        except Exception as exc:
            return {**row, "error": type(exc).__name__}
        row.update(stats)
        if analysis is None:
            row["error"] = row["error"] or "no_response"
            return row
        row.update(valid=True, model_output=analysis.model_dump(),
                   model_match=getattr(analysis, topic).value == case["expected_value"])
    facts = engine.extract(passages, analysis, "gemini" if requested else "deterministic", complete=True)
    result = next(r for r in policies.findings(config["policies"][case["policy"]], facts, config)
                  if r["rule"] == topic)
    evidence = [item["quote"] for item in result["evidence"]]
    exact = bool(evidence) and all(passages[p["position"]]["quote"] == p["quote"] for p in result["evidence"])
    expected = case["expected_evidence"]
    evidence_match = sorted(evidence) == sorted(expected)
    row.update(prediction=result["status"], severity=result["severity"], evidence=evidence,
               references=result["evidence"], exact=exact, evidence_match=evidence_match,
               verification=result["verification"], method=result["method"],
               passed=(result["status"] == case["expected_status"] and result["severity"] == case["severity"]
                       and result["verification"] != "rejected" and (not expected or evidence_match)))
    return row


def run(name, prompt, live=False, approved_micro_usd=None, interval=0):
    cases = dataset.load(name)
    config = configuration(name, cases, prompt, live)
    if live:
        budget = config["live_projection"]["maximum_micro_usd"]
        if not provider.live_enabled() or not budget or approved_micro_usd != budget:
            raise ValueError("Live configuration or exact dry-run approval missing")
        ticket = reserve_budget(budget)
        config["interval_seconds"] = interval
    record = EvaluationRun.objects.create(config=config)
    results = []
    index = 0
    for case in cases:
        if live and index and interval and case["rule"] in engine.VALUES:
            time.sleep(interval)
        result = evaluate_case(case, config)
        if result["model_requested"]:
            result["released_micro_usd"] = reconcile(ticket, result, index) if result["valid"] else 0
            index += 1
        CaseResult.objects.create(run=record, case_id=case["id"], result=result)
        results.append(result)
    record.summary = scoring.summarize(results)
    record.finished_at = timezone.now()
    record.save(update_fields=["summary", "finished_at"])
    return record


def export(record):
    summary = record.summary
    ratings = list(EvidenceRating.objects.filter(result__run=record).order_by("result__case_id").values(
        "result__case_id", "reviewer", "verdict", "reason", "created_at"))
    for rating in ratings:
        rating["created_at"] = rating["created_at"].isoformat()
    if summary:
        counts = Counter(r["verdict"] for r in ratings)
        summary = {**summary, "semantic_support": {
            "human_ratings": len(ratings), "counts": dict(counts),
            "rate": scoring.ratio(counts["supported"], len(ratings)),
        }}
    return {"id": record.pk, "started": record.created_at.isoformat(), "ratings": ratings,
            "finished": record.finished_at.isoformat() if record.finished_at else None,
            "config": record.config, "summary": summary,
            "cases": dict(record.results.order_by("pk").values_list("case_id", "result"))}


def comparison(left, right):
    if not left.summary or not right.summary:
        raise ValueError("Incomplete runs")
    for key in ("dataset_version", "mode", "policies", "schema", "source_hashes", "runner_hash"):
        if left.config[key] != right.config[key]:
            raise ValueError(f"Incompatible {key}")
    a, b = export(left), export(right)
    changes = scoring.compare(a["cases"], b["cases"])
    return {
        "runs": [left.pk, right.pk], "mode": left.config["mode"], "pending": left.config["pending"],
        "dataset_version": left.config["dataset_version"],
        "variants": [{k: r.config[k] for k in ("model", "prompt", "prompt_hash")} for r in (left, right)],
        "configuration_changes": [k for k in left.config if left.config[k] != right.config[k]],
        "summaries": [a["summary"], b["summary"]], "outcomes": dict(Counter(c["outcome"] for c in changes)),
        "prediction_changes": sum(c["prediction_changed"] for c in changes),
        "evidence_changes": sum(c["evidence_changed"] for c in changes),
        "known_cost_delta_micro_usd": right.summary["known_micro_usd"] - left.summary["known_micro_usd"],
        "mean_latency_delta_ms": scoring.delta(left.summary["mean_inference_ms"], right.summary["mean_inference_ms"]),
        "cases": changes,
    }
