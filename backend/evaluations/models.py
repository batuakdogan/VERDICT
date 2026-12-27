import uuid

from django.db import models


class Feedback(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review = models.ForeignKey("reviews.Review", on_delete=models.CASCADE)
    rule = models.CharField(max_length=32)
    reviewer = models.UUIDField()
    action = models.CharField(max_length=12)
    reason = models.TextField(blank=True)
    correction = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Candidate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feedback = models.OneToOneField(Feedback, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)


class EvaluationRun(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    config = models.JSONField()
    summary = models.JSONField(null=True)
    finished_at = models.DateTimeField(null=True)


class CaseResult(models.Model):
    run = models.ForeignKey(EvaluationRun, related_name="results", on_delete=models.CASCADE)
    case_id = models.CharField(max_length=40)
    result = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "case_id"], name="one_result_per_case")]


class EvidenceRating(models.Model):
    result = models.OneToOneField(CaseResult, on_delete=models.CASCADE)
    reviewer = models.CharField(max_length=64)
    verdict = models.CharField(max_length=16)
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
