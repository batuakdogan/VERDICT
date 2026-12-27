import json
import re
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from pydantic import ValidationError

from documents.models import Document
from documents.services import SAMPLES
from documents.views import guest
from workspaces.sessions import resolve_guest
from workspaces.views import COOKIE

from . import engine, provider
from .limits import LimitExceeded, reconcile, reserve
from .models import Review
from .policies import PRESETS, findings, snapshot


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def body(request, keys):
    if request.content_type != "application/json" or int(request.META.get("CONTENT_LENGTH") or 0) > 4096:
        raise ValueError
    if len(request.body) > 4096:
        raise ValueError
    data = json.loads(request.body)
    if not isinstance(data, dict) or data.keys() - keys:
        raise ValueError
    return data


def sample_clause(data):
    text = data.get("clause")
    if (not isinstance(text, str) or not text.strip() or len(text) > 600 or not text.isprintable()
            or data.get("synthetic") is not True or data.get("external_consent") is not True
            or engine.INJECTION.search(text)
            or re.search(r"@|https?://|www\.|(?:\d[ .()+-]*){7}|(?:api.?key|password|secret|"
                         r"bearer|private key|sk-|AIza)|[a-zA-Z0-9_-]{32,}|[.;]\s+\d+[.)]\s", text, re.I)):
        raise ValueError
    if len(re.findall(r"(?:^|\s)\d+(?:\.\d+)*[.)]?\s+[A-Z]", text)) > 1:
        raise ValueError
    return {1: {"position": 1, "number": "", "quote": text, "start": 0, "end": len(text),
                "spans": [{"paragraph": 1, "page": None, "start": 0, "end": len(text)}]}}


def describe(run):
    return {"id": run.pk, "document": run.document_id, "parent": run.parent_id,
            "created_at": run.created_at, "policy": run.policy,
            "provenance": {k: v for k, v in run.provenance.items() if k != "original_output"},
            "status": "complete" if not run.provenance.get("error") else "degraded"}


@require_GET
@guest
def playbooks(request, workspace, docs):
    return JsonResponse({"playbooks": [snapshot(name) for name in PRESETS],
                         "prompts": list(provider.PROMPTS), "live_enabled": provider.live_enabled(),
                         "notice": "Fictional clauses only. Live mode sends text to Google Gemini. "
                                   "Experimental assistant, not legal advice."})


@never_cache
@require_POST
def create(request, playground=False, pair=False):
    token = request.COOKIES.get(COOKIE, "")
    try:
        fields = {"clause", "synthetic", "external_consent"} if playground else {"document", "offline"}
        data = body(request, fields | {"playbook", "prompt"})
        policy = snapshot(data.get("playbook", "standard"))
        if pair and "prompt" in data:
            raise ValueError
        versions = ("v1", "v2") if pair else (data.get("prompt", "v1"),)
        with transaction.atomic():
            session = resolve_guest(token)
            if not session:
                return error("no_active_session", 401)
            doc = None
            if playground:
                passages = sample_clause(data)
            else:
                doc = get_object_or_404(Document, workspace_id=session.pk, status="ready",
                                        pk=UUID(str(data["document"])), sample__in=SAMPLES)
                passages = engine.retrieve(doc)
            live = provider.live_enabled() and (playground or not getattr(settings, "PUBLIC_DEMO", False)) and data.get("offline") is not True
            for version in versions:
                prompt, payload, _ = provider.request_data(passages, version)
                if engine.INJECTION.search(payload):
                    raise ValueError
                if live and len((prompt + payload).encode()) + 2048 > provider.INPUT_LIMIT:
                    return error("Input exceeds the inference limit.", 413)
            tickets = [reserve(session, request.META.get("REMOTE_ADDR"), playground, live)
                       for _ in versions]
    except (KeyError, ValueError, TypeError, RecursionError):
        return error("Invalid request. Use an approved sample or one short fictional clause with consent.")
    except LimitExceeded:
        return error("Request or inference budget exhausted.", 429)

    results = []
    for version, ticket in zip(versions, tickets):
        run = analyze(token, session, doc, passages, version, policy, live, ticket)
        if run is None:
            return error("session_expired", 401)
        results.append({**describe(run), "findings": run.findings})
    if pair:
        return JsonResponse({"results": results}, status=201)
    return JsonResponse({**describe(run), "findings": run.findings}, status=201)


def analyze(token, session, doc, passages, version, policy, live, ticket):
    prompt, payload, digest = provider.request_data(passages, version)
    stats = {"prompt": version, "prompt_hash": digest, "attempts": 0,
             "input_tokens": 0, "output_tokens": 0, "latency_ms": 0, "estimated_micro_usd": 0,
             "engine": "review-v1", "document_version": doc.checksum if doc else None}
    analysis = None
    if live:
        analysis, telemetry = provider.generator().generate(prompt, payload)
        stats.update(telemetry, requested_model=settings.GEMINI_GENERATION_MODEL)
    if analysis:
        reconcile(ticket, stats)
        stats["original_output"] = analysis.model_dump()
        mode, model = "gemini", settings.GEMINI_GENERATION_MODEL
    elif doc and (analysis := engine.fixture(doc.checksum, passages)):
        mode, model = "fixture", "synthetic-fixture-v1"
    else:
        mode, model = "deterministic", "rules-v1"
    stats.update(mode=mode, model=model, parser=doc.parser if doc else "single-clause-v1")
    if live:
        stats.update(input_rate=settings.REVIEW_INPUT_RATE, output_rate=settings.REVIEW_OUTPUT_RATE)
    facts = engine.extract(passages, analysis, mode, playground=doc is None,
                           complete=bool(doc and doc.checksum in engine.FIXTURES))
    with transaction.atomic():
        current = resolve_guest(token)
        if not current or current.pk != session.pk:
            return None
        run = Review.objects.create(workspace_id=current.pk, document=doc, facts=facts,
                                    policy=policy, provenance=stats, findings=findings(policy, facts, stats))
    return run


@require_GET
@guest
def read(request, workspace, docs, run_id, section="status", rule=None):
    run = get_object_or_404(Review, pk=run_id, workspace=workspace)
    if rule:
        if rule not in run.facts:
            return error("Unknown rule.", 404)
        return JsonResponse({"rule": rule, **run.facts[rule]})
    if section == "findings":
        return JsonResponse({"findings": run.findings})
    return JsonResponse(describe(run))


@require_POST
@guest
def recalculate(request, workspace, docs, run_id):
    original = get_object_or_404(Review, pk=run_id, workspace=workspace)
    try:
        changes = body(request, {"changes"})["changes"]
        if not isinstance(changes, dict) or not changes or not all(isinstance(v, dict) for v in changes.values()):
            raise ValueError
        policy = snapshot(original.policy["name"], changes, original.policy["rules"])
    except (ValidationError, ValueError, KeyError, TypeError, RecursionError):
        return error("Invalid policy changes.")
    try:
        reserve(resolve_guest(request.COOKIES[COOKIE]), request.META.get("REMOTE_ADDR"), False, False)
    except LimitExceeded:
        return error("Recalculation limit reached.", 429)
    provenance = {**original.provenance, "reused": str(original.pk), "attempts": 0,
                  "input_tokens": 0, "output_tokens": 0, "latency_ms": 0, "estimated_micro_usd": 0}
    run = Review.objects.create(workspace=workspace, document_id=original.document_id, parent=original,
                                policy=policy, facts=original.facts, provenance=provenance,
                                findings=findings(policy, original.facts, provenance))
    return JsonResponse({**describe(run), "findings": run.findings}, status=201)
