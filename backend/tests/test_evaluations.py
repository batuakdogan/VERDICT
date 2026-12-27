from datetime import datetime
import json
from collections import Counter
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.db import DatabaseError, transaction
from django.test import Client

from evaluations import dataset, runner, scoring
from evaluations.models import Candidate, EvaluationRun, Feedback
from reviews import provider
from reviews.models import Review
from workspaces.sessions import resolve_guest
from workspaces.views import COOKIE

pytestmark = pytest.mark.django_db(transaction=True)
API = "/api/v1/"
SAMPLE = {"clause": "Invoices are payable within 35 days.", "synthetic": True, "external_consent": True}


def guest():
    client = Client()
    assert client.post(API + "demo/sessions/").status_code == 201
    return client


def post(client, path, **fields):
    return client.post(API + path, fields, content_type="application/json")


def test_append_only_history_and_candidate_boundary(runtime):
    a, b = guest(), guest()
    run = post(a, "playground/", **SAMPLE).json()
    url = f"reviews/{run['id']}/feedback/payment/"
    original = a.get(API + url).json()["original"]
    assert original["status"] == "VIOLATION"
    approved = post(a, url, action="approve").json()
    assert post(a, f"feedback/{approved['id']}/candidate/").status_code == 404
    assert post(a, url, action="reject").status_code == 400
    assert post(a, url, action="reject", reason="Exception applies").status_code == 201
    correction = {"status": "COMPLIANT", "severity": "low", "explanation": "Override"}
    assert post(a, url, action="correct", correction=correction).status_code == 400
    event = post(a, url, action="correct", correction=correction, reason="Reviewer override").json()
    result = a.get(API + url).json()
    assert result["original"] == original
    assert [e["action"] for e in result["history"]] == ["approve", "reject", "correct"]
    assert event["reviewer"] == a.get(API + "workspaces/current/").json()["workspace_id"]
    candidate = f"feedback/{event['id']}/candidate/"
    assert post(b, candidate).status_code == 404
    assert post(b, url, action="approve").status_code == 404
    assert b.get(API + url).status_code == 404
    assert post(a, candidate).json()["status"] == "pending_human_verification"
    assert post(a, candidate).status_code == 200
    with transaction.atomic():
        resolve_guest(a.cookies[COOKIE].value)
        assert Candidate.objects.count() == 1
        with pytest.raises(DatabaseError), transaction.atomic():
            Feedback.objects.update(reason="changed")
        with pytest.raises(DatabaseError), transaction.atomic():
            EvaluationRun.objects.count()
    with transaction.atomic():
        resolve_guest(b.cookies[COOKIE].value)
        assert not Candidate.objects.exists() and not Feedback.objects.exists()
    assert all(SAMPLE["clause"] not in case["passages"] for case in dataset.load("standard"))


def test_pair_atomic_limits_and_consent(runtime):
    a, b = guest(), guest()
    path = "playground/compare/"
    assert post(a, path, **(SAMPLE | {"external_consent": False})).status_code == 400
    assert post(a, path, **SAMPLE, prompt="v2").status_code == 400
    results = post(a, path, **SAMPLE).json()["results"]
    assert [r["provenance"]["prompt"] for r in results] == ["v1", "v2"]
    assert results[0]["findings"][0]["status"] == "VIOLATION"
    assert b.get(API + f"reviews/{results[0]['id']}/findings/").status_code == 404
    assert post(a, "playground/", **SAMPLE).status_code == 201
    assert post(a, path, **SAMPLE).status_code == 429
    assert post(a, "playground/", **SAMPLE).status_code == 201


@pytest.fixture
def live_stub(settings, monkeypatch):
    settings.REVIEW_LIVE = True
    settings.REVIEW_MONTHLY_CENTS = 500
    settings.REVIEW_INPUT_RATE = 250000
    settings.REVIEW_OUTPUT_RATE = 1500000
    monkeypatch.setenv("GEMINI_API_KEY", "stub-only")
    unknown = {"value": "unknown", "citations": []}
    model = provider.Analysis.model_validate(dict(law=unknown, liability=unknown, renewal=unknown))
    stats = {"attempts": 1, "input_tokens": 100, "output_tokens": 10, "estimated_micro_usd": 40,
             "error": None, "latency_ms": 125}
    with patch("reviews.provider.Gemini.generate", return_value=(model, stats)) as mock:
        yield mock


def test_partial_pair_and_original(runtime, live_stub):
    a = guest()
    live_stub.side_effect = [(None, {"error": "timeout", "attempts": 1}), live_stub.return_value]
    left, right = post(a, "playground/compare/", **SAMPLE).json()["results"]
    assert left["status"] == "degraded" and right["status"] == "complete"
    with transaction.atomic():
        resolve_guest(a.cookies[COOKIE].value)
        assert Review.objects.get(pk=right["id"]).provenance["original_output"]["law"]["value"] == "unknown"


def test_no_budget_no_partial_calls(runtime, live_stub, settings):
    settings.REVIEW_MONTHLY_CENTS = 2
    assert post(guest(), "playground/compare/", **SAMPLE).status_code == 429
    live_stub.assert_not_called()


def test_dataset_manifest_and_splits():
    held, dev = map(dataset.load, dataset.SPLITS)
    assert len(held) == 40 and len(dev) == 10
    assert set(Counter(c["rule"] for c in held).values()) == {8}
    assert all(c["review_status"] == "pending_human_verification" for c in held + dev)
    assert not {c["id"] for c in dev} & {c["id"] for c in held}


@pytest.mark.parametrize("change", [{"expected_evidence": ["invented"]}, {"severity": "urgent"},
                                    {"review_status": "auto"}, {"rule": "nonsense"}, {}])
def test_invalid_or_leaked_examples(tmp_path, change):
    case = dataset.load("standard")[0]
    (tmp_path / "standard.jsonl").write_text(json.dumps(case | change))
    other = dataset.load("development")[0] if change else case | {"id": "clone"}
    (tmp_path / "development.jsonl").write_text(json.dumps(other))
    with pytest.raises(ValueError):
        dataset.load("standard", tmp_path)


def test_hand_scored_metrics():
    positive, negative = "VIOLATION", "COMPLIANT"
    pairs = [(positive, positive), ("MISSING_CLAUSE", None), (negative, positive),
             (negative, negative), ("INSUFFICIENT_EVIDENCE", "INSUFFICIENT_EVIDENCE")]
    result = scoring.metrics([dict(expected=e, prediction=p, expected_evidence=["source"],
                                   exact=i < 3, evidence_match=i < 2, passed=e == p, error=p is None)
                              for i, (e, p) in enumerate(pairs)])
    assert all(result[k] == 0.5 for k in ("precision", "recall", "f1", "false_positive_rate",
                                         "false_negative_rate"))
    assert result["classification_accuracy"] == result["citation_match_rate"] == 0.6
    assert result["expected_evidence_match_rate"] == 0.4
    assert result["failures"] == 1 and result["coverage"] == 0.75
    assert scoring.metrics([])["precision"] is None


def test_offline_replay_and_prompt_versions():
    with patch("reviews.provider.genai.Client") as sdk:
        first = runner.run("standard", "v1")
        second = runner.run("standard", "v2")
        again = runner.run("standard", "v1")
        sdk.assert_not_called()
    assert first.config == again.config
    assert first.config["prompt_hash"] != second.config["prompt_hash"]
    assert first.config["template"] == provider.PROMPTS["v1"]
    assert runner.export(first)["cases"] == runner.export(again)["cases"]
    assert runner.comparison(first, second)["prediction_changes"] == 0
    assert first.summary["structured_output_validity"] is None
    assert first.summary["model_cases"] == 0
    with pytest.raises(ValueError):
        runner.comparison(first, runner.run("development", "v1"))


def test_regression_and_cost_deltas():
    a = dict(prediction="VIOLATION", evidence=["A"], passed=True, estimated_micro_usd=6, latency_ms=10)
    b = dict(prediction="COMPLIANT", evidence=["B"], passed=False, estimated_micro_usd=9, latency_ms=8)
    changes = scoring.compare({"x": a, "y": b, "z": a}, {"x": b, "y": a, "z": a})
    assert [c["outcome"] for c in changes] == ["regression", "improvement", "unchanged_pass"]
    assert changes[0]["cost_delta_micro_usd"] == 3 and changes[0]["latency_delta_ms"] == -2
    assert changes[0]["prediction_changed"] and changes[0]["evidence_changed"]


def test_partial_run_accounting_and_approval(live_stub):
    plan = runner.estimate(dataset.load("development"))
    assert plan["calls"] == 6 and plan["maximum_micro_usd"] == 61440
    with pytest.raises(ValueError):
        runner.run("development", "v1", True, 1)
    live_stub.assert_not_called()
    live_stub.side_effect = [TimeoutError(), *([live_stub.return_value] * 5)]
    run = runner.run("development", "v1", True, 61440)
    assert run.results.count() == 10
    assert run.summary["pipeline"]["failures"] == 1
    assert run.summary["structured_output_validity"] == 5 / 6
    assert run.summary["known_micro_usd"] == 200 and run.summary["unknown_cost_cases"] == 1
    assert run.summary["mean_inference_ms"] == 125
    assert run.summary["input_tokens_known"] == 500 and run.summary["output_tokens_known"] == 50
    assert run.summary["semantic_support"]["rate"] is None


def test_cli_json_and_dry_run():
    out = StringIO()
    call_command("verdict", "evaluate", "--prompt", "v1", "--dry-run", "--json", stdout=out)
    assert json.loads(out.getvalue())["calls"] == 24
    assert EvaluationRun.objects.count() == 0
    out = StringIO()
    call_command("verdict", "evaluate", "--prompt", "v1", "--json", stdout=out)
    assert len(json.loads(out.getvalue())["cases"]) == 40


def test_evidence_rating_separate_from_matching():
    from django.core.management import CommandError

    run = runner.run("development", "v1")
    original = runner.export(run)
    assert original["summary"]["semantic_support"]["rate"] is None
    args = ["rate", str(run.pk), "payment-09", "partial", "--reviewer", "test-reviewer",
            "--reason", "Only part of the conclusion is supported"]
    call_command("verdict", *args, stdout=StringIO())
    with pytest.raises(CommandError):
        call_command("verdict", *args)
    updated = runner.export(run)
    assert updated["summary"]["semantic_support"]["rate"] == 0
    assert updated["cases"] == original["cases"]
    assert updated["summary"]["pipeline"] == original["summary"]["pipeline"]


def test_smoke_without_external_services(live_stub, settings, monkeypatch):
    from django.core.management import CommandError

    settings.EMBEDDING_MODE = "gemini"
    monkeypatch.setenv("EMBEDDING_INPUT_RATE", "200000")
    live_stub.return_value[0].liability = provider.Interpretation(
        value="capped", citations=[provider.Citation(position=1, quote="Liability is capped at GBP 100.")])
    with patch("documents.embeddings.Provider.embed", return_value=[1.0] * 768) as embed:
        with pytest.raises(CommandError):
            call_command("verdict", "smoke")
        embed.assert_not_called()
        live_stub.assert_not_called()
        out = StringIO()
        call_command("verdict", "smoke", "--confirm-live", stdout=out)
        report = json.loads(out.getvalue())
        assert report["dimensions"] == 768
        assert [item["prompt"] for item in report["results"]] == ["v1", "v1", "v2"]
        embed.assert_called_once()
        assert live_stub.call_count == 3


def test_daily_budget_is_atomic(settings):
    from reviews.limits import LimitExceeded, reserve_budget
    from reviews.models import Meter

    settings.REVIEW_DAILY_CENTS = 1
    settings.REVIEW_MONTHLY_CENTS = 10
    reserve_budget(9000)
    with pytest.raises(LimitExceeded):
        reserve_budget(1001)
    assert list(Meter.objects.values_list("used", flat=True)) == [9000, 9000]
    settings.REVIEW_MONTHLY_CENTS = 0
    with pytest.raises(LimitExceeded):
        reserve_budget(1000)
    assert list(Meter.objects.values_list("used", flat=True)) == [9000, 9000]


def test_reconciliation_concurrent_and_uncertain(live_stub):
    from concurrent.futures import ThreadPoolExecutor
    from django.db import connections
    from reviews.models import Meter
    from reviews.limits import reconcile, reserve_budget

    ticket = reserve_budget(20480)
    stats = live_stub.return_value[1]
    for change in ({"attempts": 2}, {"error": "timeout"}, {"input_tokens": None},
                   {"estimated_micro_usd": None}, {"output_tokens": 0}):
        assert reconcile(ticket, stats | change) == 0

    def settle(_):
        try:
            return reconcile(ticket, stats)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(settle, range(4))) == 10200
    assert reconcile(ticket, stats, 1) == 10200
    assert reconcile(ticket, stats, 2) == 0
    assert list(Meter.objects.filter(used__gt=0).values_list("used", flat=True)) == [80, 80]


@patch("reviews.limits.timezone.now", return_value=datetime.fromisoformat("2026-12-10T10:00:00+00:00"))
def test_reconciliation_rolls_back_both_meters(clock, live_stub):
    from reviews.limits import reconcile, reserve_budget
    from reviews.models import Meter

    ticket = reserve_budget(10240)
    # Simulate a missing counter after the daily update, then recover and retry.
    month = Meter.objects.get(expires_at=ticket[2])
    Meter.objects.filter(pk=month.pk).update(used=0)
    with pytest.raises(RuntimeError):
        reconcile(ticket, live_stub.return_value[1])
    assert Meter.objects.get(expires_at=ticket[1]).used == 10240
    Meter.objects.filter(pk=month.pk).update(used=10240)
    assert reconcile(ticket, live_stub.return_value[1]) == 10200


def test_daily_reservations_compete_for_remaining_budget(settings):
    from concurrent.futures import ThreadPoolExecutor
    from django.db import connections
    from reviews.limits import LimitExceeded, reserve_budget
    from reviews.models import Meter

    settings.REVIEW_DAILY_CENTS = 1
    settings.REVIEW_MONTHLY_CENTS = 10

    def attempt(_):
        try:
            reserve_budget(6000)
            return True
        except LimitExceeded:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=3) as pool:
        assert sum(pool.map(attempt, range(3))) == 1
    assert list(Meter.objects.values_list("used", flat=True)) == [6000, 6000]


def test_activity_is_private_and_reset_drops_guest_cookie(runtime):
    client, other = guest(), guest()
    run = post(client, "playground/", **SAMPLE).json()
    url = f"reviews/{run['id']}/feedback/payment/"
    post(client, url, action="approve")
    event, = client.get(API + "activity/").json()["events"]
    assert event["original"]["status"] == "VIOLATION"
    assert not event["candidate"]
    assert other.get(API + "activity/").json() == {"latest": {}, "events": []}
    assert post(client, "demo/reset/").status_code == 200
    assert client.get(API + "activity/").status_code == 401
