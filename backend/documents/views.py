from functools import wraps

from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from workspaces.sessions import resolve_guest
from workspaces.views import COOKIE

from .embeddings import provider
from .models import Document
from .services import SAMPLES, import_sample, reference, search


def guest(view):
    @never_cache
    @transaction.atomic
    @wraps(view)
    def wrapped(request, doc_id=None, **kwargs):
        session = resolve_guest(request.COOKIES.get(COOKIE, ""))
        if not session:
            return JsonResponse({"error": "no_active_session"}, status=401)
        workspace = session.workspace
        docs = Document.objects.filter(workspace=workspace, sample__in=SAMPLES.keys())
        target = get_object_or_404(docs, id=doc_id) if doc_id else docs
        try:
            return view(request, workspace, target, **kwargs)
        except ValueError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
    return wrapped


def summary(doc):
    return dict(id=doc.pk, sample=doc.sample, name=doc.name, version=doc.checksum,
                status=doc.status, error=doc.error, parser=doc.parser,
                model=doc.model, dimensions=doc.dimensions)


def piece(row):
    return dict(position=row.position, number=row.number, heading=row.heading,
                start=row.start, end=row.end, text=row.text)


@require_GET
@guest
def catalog(request, workspace, docs):
    return JsonResponse({"samples": SAMPLES, "documents": [
        summary(doc) for doc in docs.order_by("created_at")
    ]})


@require_POST
@guest
def select(request, workspace, docs, key):
    if request.META.get("CONTENT_LENGTH") not in (None, "", "0"):
        raise ValueError("This endpoint accepts a sample ID only.")
    doc, created = import_sample(workspace, key, provider(guest=True))
    return JsonResponse({**summary(doc), "raw": doc.raw}, status=201 if created else 200)


@require_GET
@guest
def details(request, workspace, doc):
    return JsonResponse({**summary(doc), "raw": doc.raw, "normalized": doc.normalized,
                         "blocks": doc.blocks})


@require_GET
@guest
def status(request, workspace, doc):
    return JsonResponse({"status": doc.status, "error": doc.error})


@require_GET
@guest
def clauses(request, workspace, doc):
    return JsonResponse({"clauses": [piece(row) for row in doc.clauses.all()]})


@require_GET
@guest
def source(request, workspace, doc, position):
    row = get_object_or_404(doc.clauses, position=position)
    start = int(request.GET.get("start", 0))
    end = int(request.GET.get("end", len(row.text)))
    return JsonResponse(reference(doc, row, start, end))


@require_POST
@guest
def lookup(request, workspace, doc):
    if request.content_type != "application/x-www-form-urlencoded":
        raise ValueError("Send URL-encoded query fields only.")
    if int(request.META.get("CONTENT_LENGTH") or 0) > 8192:
        raise ValueError("Search request exceeds 8 KiB.")
    engine = provider(guest=True)
    rows = search(workspace, doc, engine, request.POST.get("q", ""), int(request.POST.get("k", 3)))
    return JsonResponse({"mode": engine.mode, "model": engine.model, "results": [
        {**piece(row), "score": 1 - row.distance} for row in rows
    ]})
