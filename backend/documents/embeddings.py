import hashlib
import math
import os
import re
from dataclasses import dataclass

from django.conf import settings


class EmbeddingError(ValueError):
    pass


@dataclass(frozen=True)
class Provider:
    mode: str
    model: str
    dimensions: int

    def embed(self, text, *, query=False):
        if self.mode == "mock":
            # Bag-of-words hashing exercises cosine search without pretending to understand synonyms.
            vector = [0.0] * self.dimensions
            for word in re.findall(r"\w+", text.casefold()) or ["<empty>"]:
                key = hashlib.blake2s(word.encode(), digest_size=4).digest()
                vector[int.from_bytes(key) % self.dimensions] += 1.0
            return vector
        from google import genai
        from google.genai import types

        prompt = "task: search result | query: " if query else "title: Contract | text: "
        try:
            with genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                              http_options=types.HttpOptions(timeout=15000, retry_options=types.HttpRetryOptions(attempts=1))) as client:
                result = client.models.embed_content(
                    model=self.model, contents=prompt + text,
                    config=types.EmbedContentConfig(output_dimensionality=self.dimensions),
                )
                values = result.embeddings[0].values
                if (not values or len(values) != self.dimensions or not any(values)
                        or not all(math.isfinite(v) for v in values)):
                    raise ValueError
                return values
        except Exception as exc:
            raise EmbeddingError("Gemini embedding failed. Check settings and quota.") from exc


def provider(*, guest=False):
    mode = "mock" if guest else settings.EMBEDDING_MODE
    size = settings.EMBEDDING_DIMENSIONS
    if not 128 <= size <= 3072:
        raise EmbeddingError("Choose 128–3072 embedding dimensions.")
    if mode == "mock":
        return Provider(mode, "mock-token-hash-v1", size)
    if mode != "gemini" or not os.environ.get("GEMINI_API_KEY"):
        raise EmbeddingError("Live mode requires explicit Gemini configuration.")
    return Provider(mode, settings.GEMINI_EMBEDDING_MODEL, size)
