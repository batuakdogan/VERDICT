from pathlib import Path
from typing import Literal

from pydantic import Field

from reviews.engine import VALUES
from reviews.policies import Strict

DATA = Path(__file__).parent / "data"
SPLITS = ("standard", "development")
Status = Literal["COMPLIANT", "VIOLATION", "INSUFFICIENT_EVIDENCE", "MISSING_CLAUSE",
                 "REQUIRES_HUMAN_REVIEW"]
Severity = Literal["low", "medium", "high", "critical"]


class Case(Strict):
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    rule: Literal["payment", "termination", "liability", "renewal", "law"]
    policy: Literal["standard", "flexible"]
    passages: list[str] = Field(min_length=1)
    expected_status: Status
    expected_value: str | None
    expected_evidence: list[str]
    severity: Severity
    explanation: str = Field(min_length=1)
    review_status: Literal["pending_human_verification", "verified"]


def load(split, root=DATA):
    if split not in SPLITS:
        raise ValueError("Unknown dataset")
    ids, texts, cases = set(), set(), []
    for name in SPLITS:
        for line in (root / f"{name}.jsonl").read_text().splitlines():
            case = Case.model_validate_json(line)
            text = " ".join(" ".join(case.passages).casefold().split())
            if case.id in ids or text in texts:
                raise ValueError("Duplicate ID or overlapping input across datasets")
            if any(not p.strip() or len(p) > 1600 for p in case.passages):
                raise ValueError("Invalid passage")
            if not set(case.expected_evidence) <= set(case.passages):
                raise ValueError("Expected evidence not in source")
            if case.expected_status == "MISSING_CLAUSE" and case.expected_evidence:
                raise ValueError("Missing clauses cannot have quotations")
            if case.expected_status in ("COMPLIANT", "VIOLATION") and not case.expected_evidence:
                raise ValueError("Expected evidence required")
            allowed = VALUES[case.rule] | {"unknown", "ambiguous"} if case.rule in VALUES else {None}
            if case.expected_value not in allowed:
                raise ValueError("Invalid interpretation label")
            ids.add(case.id)
            texts.add(text)
            if name == split:
                cases.append(case.model_dump())
    if not cases:
        raise ValueError("Empty dataset")
    return cases
