import uuid

from django.db import models


class Review(models.Model):
    """Append-only snapshots. The API role can select and insert only."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE)
    document = models.ForeignKey("documents.Document", null=True, on_delete=models.CASCADE)
    parent = models.ForeignKey("self", null=True, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    policy = models.JSONField()
    facts = models.JSONField()
    findings = models.JSONField()
    provenance = models.JSONField()


class Meter(models.Model):
    """Counters contain no contract text or raw client identifiers."""
    key = models.CharField(max_length=64, primary_key=True)
    used = models.BigIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)
