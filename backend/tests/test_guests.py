from datetime import timedelta
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction
from django.test import Client
from django.utils import timezone

from workspaces.models import GuestSession, Workspace
from workspaces.sessions import create_guest, digest, resolve_guest, set_context
from workspaces.views import COOKIE

pytestmark = pytest.mark.django_db(transaction=True)
START = "/api/v1/demo/sessions/"
CURRENT = "/api/v1/workspaces/current/"


@pytest.fixture
def runtime():
    # Use the same restricted role as the server, including between transactions.
    with connection.cursor() as cursor:
        cursor.execute("SET ROLE verdict_app")
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")


def test_vector(client):
    assert client.get("/health/").json()["pgvector"]
    with connection.cursor() as cursor:
        cursor.execute("SELECT '[1,0]'::vector <-> '[1,1]'::vector")
        assert cursor.fetchone() == (1.0,)


def test_csrf_and_cookie(runtime):
    browser = Client(enforce_csrf_checks=True)
    assert browser.post(START).status_code == 403
    assert browser.get(CURRENT).status_code == 401
    response = browser.post(START, HTTP_X_CSRFTOKEN=browser.cookies["csrftoken"].value)
    assert response.status_code == 201
    cookie = response.cookies[COOKIE]
    assert cookie["httponly"] and cookie["samesite"] == "Strict"
    assert cookie["max-age"] == 7200
    assert cookie.value not in response.content.decode()
    assert "no-store" in response["Cache-Control"]
    assert browser.get(CURRENT).json() == response.json()


def test_guest_isolation_and_reuse(runtime):
    a, b = Client(), Client()
    first = a.post(START).json()
    other = b.post(START).json()
    assert first["workspace_id"] != other["workspace_id"]
    assert a.post(START).json() == first
    assert a.get(CURRENT, {"workspace_id": other["workspace_id"]}).json() == first
    assert b.get(CURRENT).json() == other
    assert a.get(START).status_code == 405


@pytest.mark.parametrize("invalid", ["", "bad", "x" * 43, "x" * 512])
def test_reject_bad_cookie(runtime, invalid):
    browser = Client()
    browser.cookies[COOKIE] = invalid
    assert browser.get(CURRENT).status_code == 401


def test_database_isolation_on_reused_connection(runtime):
    token, a = create_guest()
    other_token, b = create_guest()
    assert Workspace.objects.count() == GuestSession.objects.count() == 0
    for credential, expected in [(token, a), (other_token, b), (token, a)]:
        with transaction.atomic():
            assert resolve_guest(credential) == expected
            assert list(Workspace.objects.values_list("id", flat=True)) == [expected.pk]
            assert GuestSession.objects.get().token_digest == digest(credential)
        assert not Workspace.objects.exists()
        assert not GuestSession.objects.exists()
    with transaction.atomic():
        resolve_guest(token)
        set_context("verdict.workspace", b.pk)
        assert not Workspace.objects.exists()


def test_database_denies_out_of_scope_writes(runtime):
    token, _ = create_guest()
    with transaction.atomic():
        resolve_guest(token)
        with pytest.raises(DatabaseError, match="row-level security"), transaction.atomic():
            Workspace.objects.create(id=uuid4())
        with pytest.raises(DatabaseError, match="permission denied"), transaction.atomic():
            GuestSession.objects.all().delete()


def test_expiry_and_cleanup():
    token, expired = create_guest()
    _, active = create_guest()
    GuestSession.objects.filter(pk=expired.pk).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL ROLE verdict_app")
        set_context("verdict.token_digest", digest(token))
        set_context("verdict.workspace", expired.pk)
        assert not GuestSession.objects.exists()
        assert not Workspace.objects.exists()
    browser = Client()
    browser.cookies[COOKIE] = token
    assert browser.get(CURRENT).status_code == 401
    call_command("cleanup_guests")
    call_command("cleanup_guests")
    assert Workspace.objects.get().pk == active.pk
    assert GuestSession.objects.get().pk == active.pk


def test_context_requires_transaction():
    with pytest.raises(RuntimeError):
        set_context("verdict.workspace", uuid4())


def test_no_upload_route(client):
    assert client.post("/api/v1/documents/").status_code == 404
