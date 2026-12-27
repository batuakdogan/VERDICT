import hashlib
import json
import os
import time
from pathlib import Path
from typing import Literal, Protocol

import httpx
from django.conf import settings
from google import genai
from google.genai import errors, types
from pydantic import Field, ValidationError

from .policies import Strict


class Citation(Strict):
    position: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1600)


class Interpretation(Strict):
    value: Literal["capped", "uncapped", "automatic", "explicit", "england_wales",
                   "new_york", "delaware", "ambiguous", "unknown"]
    citations: list[Citation] = Field(max_length=6)


class Analysis(Strict):
    liability: Interpretation
    renewal: Interpretation
    law: Interpretation


class Generator(Protocol):
    def generate(self, prompt: str, payload: str) -> tuple[Analysis | None, dict]: ...


PROMPTS = {v: (Path(__file__).parent / "prompts" / f"{v}.txt").read_text() for v in ("v1", "v2")}
INPUT_LIMIT = 8192
OUTPUT_LIMIT = 2048
ATTEMPTS = 2


def request_data(passages, version):
    prompt = PROMPTS[version]
    payload = json.dumps([{"position": n, "source": p["quote"]} for n, p in passages.items()],
                         ensure_ascii=False)
    return prompt, payload, hashlib.sha256(prompt.encode()).hexdigest()


def cost(inputs, outputs):
    # Round up to integer microdollars.
    return (inputs * settings.REVIEW_INPUT_RATE + outputs * settings.REVIEW_OUTPUT_RATE + 999999) // 1000000


def live_enabled():
    return bool(settings.REVIEW_LIVE and os.getenv("GEMINI_API_KEY")
                and settings.REVIEW_MONTHLY_CENTS > 0 and settings.REVIEW_INPUT_RATE > 0
                and settings.REVIEW_OUTPUT_RATE > 0 and settings.GEMINI_GENERATION_MODEL)


def generator() -> Generator:
    return Gemini()


class Gemini:
    def generate(self, prompt, payload):
        start = time.monotonic()
        stats = {"attempts": 0, "input_tokens": None, "output_tokens": None,
                 "estimated_micro_usd": None, "error": None}
        result = None
        try:
            with genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(
                timeout=12000, retry_options=types.HttpRetryOptions(attempts=1)
            )) as client:
                for attempt in range(ATTEMPTS):
                    stats["attempts"] += 1
                    try:
                        response = client.models.generate_content(
                            model=settings.GEMINI_GENERATION_MODEL, contents=payload,
                            config=types.GenerateContentConfig(
                                system_instruction=prompt, temperature=0, tools=[],
                                max_output_tokens=OUTPUT_LIMIT, response_mime_type="application/json",
                                response_json_schema=Analysis.model_json_schema(),
                            ),
                        )
                        break
                    except errors.APIError as exc:
                        if exc.code not in (429, 500, 502, 503, 504) or attempt + 1 == ATTEMPTS:
                            raise
                        time.sleep(65 if exc.code == 429 else 1)
                usage = response.usage_metadata
                if usage and usage.prompt_token_count is not None and usage.candidates_token_count is not None:
                    inputs = usage.prompt_token_count
                    outputs = usage.candidates_token_count + (usage.thoughts_token_count or 0)
                    outputs = max(outputs, (getattr(usage, "total_token_count", None) or 0) - inputs)
                    stats.update(input_tokens=inputs, output_tokens=outputs,
                                 estimated_micro_usd=cost(inputs, outputs))
                if not response.candidates or response.candidates[0].finish_reason != "STOP":
                    raise ValueError("Incomplete response")
                result = Analysis.model_validate_json(response.text or "")
        except (TimeoutError, httpx.TimeoutException):
            stats["error"] = "timeout"
        except (ValidationError, ValueError):
            stats["error"] = "invalid_output"
        except Exception:
            # SDK errors may contain credentials or contract text.
            stats["error"] = "provider_unavailable"
        stats["latency_ms"] = round((time.monotonic() - start) * 1000)
        return result, stats
