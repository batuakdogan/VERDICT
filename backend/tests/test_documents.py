import hashlib
from io import StringIO
from urllib.parse import urlencode
from unittest.mock import patch

import pytest
from django.core.management import call_command, CommandError
from django.db import DatabaseError, transaction
from django.test import Client

from documents.embeddings import EmbeddingError, Provider, provider
from documents.models import Clause, Document
from documents.services import import_sample, ingest, search
from workspaces.models import Workspace
from workspaces.sessions import create_guest, resolve_guest

pytestmark = pytest.mark.django_db(transaction=True)
ROOT = "/api/v1/documents/"


def browser():
    client = Client()
    assert client.post("/api/v1/demo/sessions/").status_code == 201
    return client


def test_catalog_and_restrictions(runtime):
    assert Client().get(ROOT + "catalog/").status_code == 401
    a = browser()
    assert len(a.get(ROOT + "catalog/").json()["samples"]) == 3
    assert a.post(ROOT + "samples/other/", data=b"", content_type="text/plain").status_code == 400
    assert a.post(ROOT + "samples/nda/", {"text": "private"}).status_code == 400
    assert a.post(ROOT, {"file": "fake"}).status_code == 404


def select(client, key):
    return client.post(ROOT + f"samples/{key}/", data=b"", content_type="text/plain")


def test_end_to_end(runtime):
    a, b = browser(), browser()
    doc = select(a, "saas")
    assert doc.status_code == 201 and doc.json()["status"] == "ready"
    assert select(a, "saas").status_code == 200
    url = ROOT + doc.json()["id"] + "/"
    assert a.get(url + "status/").json()["status"] == "ready"
    assert select(a, "nda").status_code == 201
    assert len(a.get(ROOT + "catalog/").json()["documents"]) == 2
    assert not b.get(ROOT + "catalog/").json()["documents"]
    rows = a.get(url + "clauses/").json()["clauses"]
    row = next(r for r in rows if r["number"] == "2.1")
    source = url + f"clauses/{row['position']}/source/"
    start = row["text"].index("45 days")
    result = a.get(source, {"start": start, "end": start + 7}).json()
    assert result["quote"] == "45 days"
    raw = a.get(url).json()["raw"]
    assert raw[result["start"]:result["end"]] == "45 days"
    assert a.get(source, {"end": 10000}).status_code == 400
    def find(**fields):
        return a.post(url + "search/", urlencode(fields),
                      content_type="application/x-www-form-urlencoded")
    found = find(q="quarterly subscription invoice 45 days", k=1).json()
    assert found["mode"] == "mock" and len(found["results"]) == 1
    assert found["results"][0]["number"] == "2.1"
    for path in (url, source, url + "status/", url + "clauses/"):
        assert b.get(path).status_code == 404
    assert b.post(url + "search/", {"q": "payment"}).status_code == 404
    assert find(q="payment", k=21).status_code == 400
    assert find(q="x" * 501).status_code == 400
    assert a.post(url + "search/", {"q": "files"}).status_code == 400


def test_database_boundaries(runtime):
    token, a = create_guest()
    other, b = create_guest()
    with transaction.atomic():
        resolve_guest(token)
        doc, _ = import_sample(a.workspace, "nda", provider())
        assert Clause.objects.exists()
    assert not Document.objects.exists() and not Clause.objects.exists()
    with transaction.atomic():
        resolve_guest(other)
        assert not Document.objects.exists() and not Clause.objects.exists()
        with pytest.raises(DatabaseError), transaction.atomic():
            Clause.objects.create(document=doc, start=0, end=2, text="hi", position=999, embedding=[1])
        with pytest.raises(DatabaseError), transaction.atomic():
            ingest(b.workspace, "secret.txt", b"private", provider())


def test_versioning_and_dimensions(settings):
    space = Workspace.objects.create()
    body = b"1. Terms are due."
    doc, created = ingest(space, "terms.txt", body, provider())
    assert created and doc.checksum == hashlib.sha256(body).hexdigest()
    assert ingest(space, "copy.txt", body, provider()) == (doc, False)
    assert ingest(space, "terms.txt", b"New version.", provider())[0].pk != doc.pk
    settings.EMBEDDING_DIMENSIONS = 256
    engine = provider()
    second, _ = ingest(space, "terms.txt", body, engine)
    assert second.pk != doc.pk
    assert search(space, second, engine, "due", 1)[0].document_id == second.pk
    with pytest.raises(ValueError):
        search(space, doc, engine, "due", 1)
    with pytest.raises(ValueError):
        search(Workspace.objects.create(), second, engine, "due", 1)


def test_failure_retry():
    space = Workspace.objects.create()
    args = (space, "a.txt", b"1. First.\n2. Second.", provider())
    with patch.object(Provider, "embed", side_effect=EmbeddingError("offline")):
        doc, _ = ingest(*args)
    assert doc.status == "failed" and doc.error == "offline" and not doc.clauses.exists()
    assert ingest(*args)[0].status == "failed"
    ready, _ = ingest(*args, retry=True)
    assert ready.pk == doc.pk and ready.status == "ready" and ready.clauses.count() == 2


def test_private_command(tmp_path):
    path = tmp_path / "local.txt"
    path.write_text("Fees and payment.")
    out = StringIO()
    call_command("import_contract", str(path), query="Fees", stdout=out)
    assert "Fees and payment." in out.getvalue()
    _, guest = create_guest()
    with pytest.raises(CommandError):
        call_command("import_contract", str(path), workspace=guest.pk)
    assert not Document.objects.filter(workspace=guest.workspace).exists()


def test_gemini_sdk_without_network(settings, monkeypatch):
    settings.EMBEDDING_MODE = "gemini"
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(EmbeddingError):
        provider()
    assert provider(guest=True).mode == "mock"
    monkeypatch.setenv("GEMINI_API_KEY", "unused-test-placeholder")
    with patch("google.genai.Client") as client:
        embed = client.return_value.__enter__.return_value.models.embed_content
        embed.return_value.embeddings = [type("Vector", (), {"values": [1] * 768})()]
        assert len(provider().embed("renewal", query=True)) == 768
        assert embed.call_args.kwargs["contents"].startswith("task: search result")
        embed.return_value.embeddings = []
        with pytest.raises(EmbeddingError):
            provider().embed("example")


@pytest.mark.parametrize("key", ["nda", "saas", "service"])
def test_all_sample_offsets_round_trip(key):
    from documents.services import reference
    from documents.parsing import normalize

    doc, _ = import_sample(Workspace.objects.create(), key, provider())
    assert doc.status == "ready"
    assert doc.clauses.count() >= 6
    for row in doc.clauses.all():
        mapped = reference(doc, row)
        assert normalize(mapped["quote"]) == row.text
        assert doc.raw[mapped["start"]:mapped["end"]] == mapped["quote"]
        assert mapped["spans"]


def test_same_text_other_workspace_is_independent():
    first, second = Workspace.objects.create(), Workspace.objects.create()
    a, _ = import_sample(first, "saas", provider())
    b, _ = import_sample(second, "saas", provider())
    assert a.checksum == b.checksum and a.pk != b.pk
    assert {c.document_id for c in search(first, a, provider(), "payment", 20)} == {a.pk}


def test_session_cleanup_cascades_to_clauses():
    from django.utils import timezone
    from workspaces.models import GuestSession

    _, session = create_guest()
    doc, _ = import_sample(session.workspace, "service", provider())
    GuestSession.objects.filter(pk=session.pk).update(expires_at=timezone.now())
    call_command("cleanup_guests")
    assert not Document.objects.filter(pk=doc.pk).exists()
    assert not Clause.objects.filter(document_id=doc.pk).exists()
