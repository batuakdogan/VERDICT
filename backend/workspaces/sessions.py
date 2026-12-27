"""Guest lookups use a cookie digest, never a caller-provided workspace ID."""
import hashlib
import re
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from .models import GuestSession, Workspace


def set_context(key, value):
    if not connection.in_atomic_block:
        raise RuntimeError("Guest context requires a transaction")
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config(%s, %s, true)", [key, str(value)])


def digest(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


@transaction.atomic
def create_guest():
    token = secrets.token_urlsafe(32)
    workspace_id = uuid.uuid4()
    token_digest = digest(token)
    set_context("verdict.token_digest", token_digest)
    set_context("verdict.workspace", workspace_id)
    workspace = Workspace.objects.create(id=workspace_id)
    session = GuestSession.objects.create(
        workspace=workspace,
        token_digest=token_digest,
        expires_at=timezone.now() + timedelta(seconds=settings.GUEST_TTL_SECONDS),
    )
    return token, session


def resolve_guest(token):
    """Caller keeps the transaction open for all subsequent workspace queries."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
        return None
    token_digest = digest(token)
    set_context("verdict.token_digest", token_digest)
    session = GuestSession.objects.filter(
        token_digest=token_digest, expires_at__gt=timezone.now()
    ).first()
    if session:
        set_context("verdict.workspace", session.workspace_id)
    return session
