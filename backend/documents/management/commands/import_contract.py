import json
import os
from pathlib import Path
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from documents.embeddings import EmbeddingError, provider
from documents.parsing import MAX_BYTES, validate
from documents.services import ingest, reference, search
from reviews.limits import LimitExceeded, reserve_budget
from reviews.provider import live_enabled
from workspaces.models import Workspace


class MeteredEmbedding:
    def __init__(self, engine):
        self.engine = engine
        self.model = engine.model
        self.dimensions = engine.dimensions
        self.mode = engine.mode

    def embed(self, text, *, query=False):
        rate = int(os.getenv("EMBEDDING_INPUT_RATE", "0"))
        if not live_enabled() or rate <= 0 or len(text.encode()) > 8000:
            raise EmbeddingError("Live embedding disabled, unpriced or over input limit.")
        try:
            reserve_budget((8192 * rate + 999999) // 1000000)
        except LimitExceeded:
            raise EmbeddingError("Inference budget exhausted.") from None
        return self.engine.embed(text, query=query)



class Command(BaseCommand):
    help = "Operator-only import into an isolated local workspace without a guest session."

    def add_arguments(self, parser):
        parser.add_argument("file", type=Path)
        parser.add_argument("--workspace", type=UUID)
        parser.add_argument("--query")
        parser.add_argument("--retry", action="store_true")
        parser.add_argument("--allow-external", action="store_true")

    def handle(self, file, workspace, query, retry, allow_external, **options):
        try:
            engine = provider()
            if engine.mode != "mock" and not allow_external:
                raise CommandError("External processing requires --allow-external.")
            if engine.mode == "gemini":
                engine = MeteredEmbedding(engine)
            if not file.is_file():
                raise CommandError("Choose a regular file.")
            with file.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
            validate(file.name, data)
            if workspace:
                owner = Workspace.objects.get(pk=workspace, guestsession__isnull=True)
            else:
                owner = Workspace.objects.create()
            doc, created = ingest(owner, file.name, data, engine, retry=retry)
            self.stdout.write(json.dumps(dict(workspace=str(owner.pk), document=str(doc.pk),
                                              created=created, mode=engine.mode, status=doc.status)))
            if doc.status != "ready":
                raise CommandError(doc.error or "Processing already in progress.")
            if query:
                for row in search(owner, doc, engine, query, 3):
                    self.stdout.write(json.dumps(reference(doc, row), ensure_ascii=False))
        except Workspace.DoesNotExist:
            raise CommandError("Unknown private workspace.") from None
        except (ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc
