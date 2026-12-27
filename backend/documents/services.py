import hashlib
from pathlib import Path

from django.db import transaction
from pgvector.django import CosineDistance

from . import parsing
from .embeddings import EmbeddingError
from .models import Clause, Document

SAMPLES = {
    "nda": "Mutual Non-Disclosure Agreement",
    "saas": "Software Subscription Agreement",
    "service": "Managed Services Agreement",
}


def import_sample(workspace, key, engine):
    if key not in SAMPLES:
        raise parsing.InvalidDocument("Unknown sample.")
    path = Path(__file__).parent / "samples" / f"{key}.txt"
    return ingest(workspace, path.name, path.read_bytes(), engine, sample=key)


def ingest(workspace, name, data, engine, *, sample="", content_type=None, retry=False):
    ext = parsing.validate(name, data, content_type)
    checksum = hashlib.sha256(data).hexdigest()
    document, created = Document.objects.get_or_create(
        workspace=workspace, checksum=checksum, parser=parsing.VERSION,
        model=engine.model, dimensions=engine.dimensions,
        defaults={"name": Path(name).name[-200:], "sample": sample},
    )
    if not created:
        if not retry or not Document.objects.filter(pk=document.pk, status="failed").update(
            status="processing", error=""
        ):
            return document, False
        document.error = ""
    try:
        raw, blocks = parsing.extract(ext, data)
        pieces = list(parsing.segments(raw, blocks))
        if not pieces or len(pieces) > 1000:
            raise parsing.InvalidDocument("Expected 1–1000 clauses.")
        rows = [
            Clause(document=document, position=i, **piece,
                   embedding=engine.embed(piece["heading"] + " " + piece["text"]))
            for i, piece in enumerate(pieces, 1)
        ]
        with transaction.atomic():
            Clause.objects.bulk_create(rows, batch_size=50)
            document.raw, document.blocks = raw, blocks
            document.normalized = parsing.normalize(raw)
            document.status = "ready"
            document.save(update_fields=["raw", "blocks", "normalized", "status"])
    except Exception as exc:
        document.status = "failed"
        document.error = str(exc) if isinstance(exc, (parsing.InvalidDocument, EmbeddingError)) else (
            "Processing failed. Check the parser or database and retry."
        )
        document.save(update_fields=["status", "error"])
        if not isinstance(exc, (parsing.InvalidDocument, EmbeddingError)):
            raise
    return document, created


def search(workspace, document, engine, query, k):
    if document.workspace_id != workspace.pk or document.status != "ready":
        raise ValueError("Document unavailable.")
    if (document.model, document.dimensions) != (engine.model, engine.dimensions):
        raise ValueError("Embedding configuration changed. Reimport the document.")
    if not query.strip() or len(query) > 500 or not 1 <= k <= 20:
        raise ValueError("Use a 1–500 character query and k between 1 and 20.")
    vector = engine.embed(query, query=True)
    return Clause.objects.filter(
        document=document, document__workspace=workspace,
        document__model=engine.model, document__dimensions=engine.dimensions,
    ).annotate(distance=CosineDistance("embedding", vector)).order_by("distance", "position")[:k]


def reference(document, clause, start=0, end=None):
    if clause.document_id != document.pk:
        raise ValueError("Wrong document.")
    end = len(clause.text) if end is None else end
    a, b = parsing.raw_range(document.raw[clause.start:clause.end], start, end)
    a, b = a + clause.start, b + clause.start
    spans = [
        {**block, "start": max(a, block["start"]), "end": min(b, block["end"])}
        for block in document.blocks if block["start"] < b and block["end"] > a
    ]
    return {"document": str(document.pk), "version": document.checksum, "parser": document.parser,
            "start": a, "end": b, "quote": document.raw[a:b], "spans": spans}
