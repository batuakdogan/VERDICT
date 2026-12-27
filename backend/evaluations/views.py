from typing import Literal

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_http_methods
from pydantic import Field

from documents.views import guest
from reviews.models import Review
from reviews.policies import Strict
from reviews.views import body, error

from .dataset import Severity, Status
from .models import Candidate, Feedback


class Correction(Strict):
    status: Status
    severity: Severity
    explanation: str = Field(min_length=1, max_length=800)


class Decision(Strict):
    action: Literal["approve", "reject", "correct"]
    reason: str = Field(default="", max_length=800)
    correction: Correction | None = None


def details(event):
    return {"id": event.pk, "review": event.review_id, "rule": event.rule, "reviewer": event.reviewer,
            "action": event.action, "reason": event.reason, "correction": event.correction,
            "created_at": event.created_at}


@require_http_methods(["GET", "POST"])
@guest
def feedback(request, workspace, docs, run_id, rule):
    run = get_object_or_404(Review, pk=run_id, workspace=workspace)
    original = next((row for row in run.findings if row["rule"] == rule), None)
    if not original:
        return error("Unknown finding.", 404)
    if request.method == "GET":
        events = Feedback.objects.filter(review=run, rule=rule).order_by("created_at", "id")
        return JsonResponse({"original": original, "history": [details(e) for e in events]})
    try:
        decision = Decision.model_validate(body(request, set(Decision.model_fields)))
        if decision.action != "approve" and not decision.reason.strip():
            raise ValueError
        if (decision.action == "correct") != bool(decision.correction):
            raise ValueError
        for text in (decision.reason, decision.correction.explanation if decision.correction else ""):
            if text and (not text.strip() or not text.isprintable()):
                raise ValueError
    except (ValueError, RecursionError):
        return error("Invalid decision. Rejection and correction require a reason.")
    event = Feedback.objects.create(review=run, reviewer=workspace.pk, rule=rule, **decision.model_dump())
    return JsonResponse(details(event), status=201)


@require_POST
@guest
def nominate(request, workspace, docs, event_id):
    event = get_object_or_404(Feedback, pk=event_id, review__workspace=workspace, action="correct")
    candidate, created = Candidate.objects.get_or_create(feedback=event)
    return JsonResponse({"id": candidate.pk, "feedback": event.pk, "status": "pending_human_verification"},
                        status=201 if created else 200)


@require_http_methods(["GET"])
@guest
def activity(request, workspace, docs):
    """Restore review state without storing guest data in the browser."""
    from reviews.views import describe

    runs = Review.objects.filter(workspace=workspace, document__isnull=False).order_by("-created_at")
    latest = {}
    for run in runs.select_related("document"):
        if run.document.sample not in latest:
            latest[run.document.sample] = {**describe(run), "findings": run.findings}
    events = Feedback.objects.filter(review__workspace=workspace).select_related(
        "candidate", "review__document").order_by("-created_at")
    return JsonResponse({"latest": latest, "events": [
        {**details(event), "candidate": hasattr(event, "candidate"),
         "sample": event.review.document.sample if event.review.document_id else None,
         "original": next(row for row in event.review.findings if row["rule"] == event.rule)}
        for event in events
    ]})
