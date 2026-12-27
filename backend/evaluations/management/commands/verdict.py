import json
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from documents.embeddings import EmbeddingError, provider as embedder
from evaluations import dataset, runner
from evaluations.models import EvaluationRun, EvidenceRating
from reviews import provider
from reviews.limits import LimitExceeded, reconcile, reserve_budget


def smoke(approve):
    rate = int(os.environ.get("EMBEDDING_INPUT_RATE", "0"))
    if not provider.live_enabled() or rate <= 0 or not approve:
        raise ValueError("Smoke requires live settings, embedding price and --confirm-live")
    embedding = embedder()
    if embedding.mode != "gemini":
        raise ValueError("Select EMBEDDING_MODE=gemini")
    ticket = reserve_budget(3 * provider.ATTEMPTS * provider.cost(provider.INPUT_LIMIT, provider.OUTPUT_LIMIT)
                   + (rate * 1024 + 999999) // 1000000)
    text = "Liability is capped at GBP 100."
    vector = embedding.embed(text)
    results = []
    for label, version in (("analysis", "v1"), ("comparison", "v1"), ("comparison", "v2")):
        prompt, payload, digest = provider.request_data({1: {"quote": text}}, version)
        result, stats = provider.generator().generate(prompt, payload)
        if not result or result.liability.value != "capped" or not any(
            c.position == 1 and c.quote == text for c in result.liability.citations
        ):
            raise CommandError(f"Generation smoke failed: {label} {version}")
        reconcile(ticket, stats, len(results))
        results.append({"step": label, "prompt": version, "hash": digest, "stats": stats,
                        "result": result.model_dump()})
    return {"generation": settings.GEMINI_GENERATION_MODEL, "results": results,
            "comparison_equal": results[1]["result"] == results[2]["result"],
            "embedding": embedding.model, "dimensions": len(vector)}


class Command(BaseCommand):
    help = "Run a versioned evaluation, inspect cases, export results or compare paired runs."

    def add_arguments(self, parser):
        commands = parser.add_subparsers(dest="operation", required=True)
        cases = commands.add_parser("cases")
        cases.add_argument("action", choices=["list"])
        evaluate = commands.add_parser("evaluate")
        evaluate.add_argument("--prompt", choices=provider.PROMPTS, required=True)
        evaluate.add_argument("--dry-run", action="store_true")
        evaluate.add_argument("--live", action="store_true")
        evaluate.add_argument("--approve-micro-usd", type=int)
        compare = commands.add_parser("compare")
        compare.add_argument("--runs", type=int, nargs=2, required=True)
        export = commands.add_parser("export")
        export.add_argument("id", type=int)
        rate = commands.add_parser("rate")
        rate.add_argument("id", type=int)
        rate.add_argument("case")
        rate.add_argument("verdict", choices=["supported", "partial", "unsupported"])
        rate.add_argument("--reviewer", required=True)
        rate.add_argument("--reason", required=True)
        check = commands.add_parser("smoke")
        check.add_argument("--confirm-live", action="store_true")
        for sub in (cases, evaluate):
            sub.add_argument("--dataset", choices=dataset.SPLITS, default="standard")
        for sub in (cases, evaluate, compare, export, rate, check):
            sub.add_argument("--json", action="store_true")

    def handle(self, operation, **opts):
        try:
            if operation == "cases":
                data = dataset.load(opts["dataset"])
            elif operation == "evaluate":
                name, prompt = opts["dataset"], opts["prompt"]
                if opts["dry_run"]:
                    data = {"dataset": name, "prompt": prompt, "model": settings.GEMINI_GENERATION_MODEL,
                            **runner.estimate(dataset.load(name))}
                else:
                    data = runner.export(runner.run(name, prompt, opts["live"], opts["approve_micro_usd"]))
            elif operation == "compare":
                data = runner.comparison(*(EvaluationRun.objects.get(pk=i) for i in opts["runs"]))
            elif operation == "rate":
                record = EvaluationRun.objects.get(pk=opts["id"])
                result = record.results.filter(case_id=opts["case"]).first()
                reviewer, reason = opts["reviewer"].strip(), opts["reason"].strip()
                if not result or result.result["error"] or not 1 <= len(reviewer) <= 64 or not reason:
                    raise CommandError("Provide a completed case, reviewer alias and reason")
                rating, created = EvidenceRating.objects.get_or_create(
                    result=result, defaults=dict(reviewer=reviewer, reason=reason, verdict=opts["verdict"]))
                if not created:
                    raise CommandError("This case result is already rated")
                data = {"case": result.case_id, "rating": rating.verdict}
            elif operation == "export":
                data = runner.export(EvaluationRun.objects.get(pk=opts["id"]))
            else:
                data = smoke(opts["confirm_live"])
        except (LimitExceeded, EvaluationRun.DoesNotExist, ValueError, EmbeddingError) as exc:
            raise CommandError(str(exc) or "Budget exhausted or run unavailable") from exc

        if opts["json"] or operation == "export":
            self.stdout.write(json.dumps(data, ensure_ascii=False, indent=2))
        elif operation == "cases":
            for case in data:
                self.stdout.write(f"{case['id']:18} {case['expected_status']:24} {case['review_status']}")
        elif operation == "compare":
            self.stdout.write(f"{data['mode']} | pending labels {data['pending']} | {data['outcomes']}")
            self.stdout.write(f"Prediction changes {data['prediction_changes']} | evidence changes {data['evidence_changes']}")
            self.stdout.write(f"Known cost delta (micro USD) {data['known_cost_delta_micro_usd']} | "
                              f"Mean inference delta (ms) {data['mean_latency_delta_ms']}")
            for case in data["cases"]:
                if case["outcome"] in ("improvement", "regression") or case["prediction_changed"] or case["evidence_changed"]:
                    self.stdout.write(f"{case['id']} {case['outcome']} {case['before']['prediction']} -> {case['after']['prediction']}")
        elif "summary" in data:
            config = data["config"]
            self.stdout.write(f"Run {data['id']} | {config['dataset']} | {config['mode']} | {config['prompt']} | "
                              f"{config['model']} | {config['pending']} pending labels")
            self.stdout.write(json.dumps(data["summary"], indent=2))
        else:
            self.stdout.write(json.dumps(data, indent=2))
