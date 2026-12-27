import uuid

from django.db import models
from pgvector.django import VectorField


class Document(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing"
        READY = "ready"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    name = models.CharField(max_length=200)
    sample = models.CharField(max_length=32, blank=True)
    checksum = models.CharField(max_length=64)
    parser = models.CharField(max_length=32)
    model = models.CharField(max_length=128)
    dimensions = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status, default=Status.PROCESSING)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    raw = models.TextField(blank=True)
    normalized = models.TextField(blank=True)
    blocks = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "checksum", "parser", "model", "dimensions"],
                name="unique_document_build",
            )
        ]


class Clause(models.Model):
    document = models.ForeignKey(Document, related_name="clauses", on_delete=models.CASCADE)
    position = models.PositiveIntegerField()
    number = models.TextField(blank=True)
    heading = models.TextField(blank=True)
    start = models.PositiveIntegerField()
    end = models.PositiveIntegerField()
    text = models.TextField()
    embedding = VectorField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["document", "position"], name="unique_clause_order"),
            models.CheckConstraint(condition=models.Q(end__gt=models.F("start")), name="valid_span"),
        ]
