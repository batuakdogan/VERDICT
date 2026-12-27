import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Rule(Strict):
    severity: Literal["low", "medium", "high", "critical"]
    required: bool = True


class Days(Rule):
    days: int = Field(ge=1, le=365)


class Law(Rule):
    jurisdiction: Literal["england_wales", "new_york", "delaware"]


class Policy(Strict):
    payment: Days
    liability: Rule
    termination: Days
    renewal: Rule
    law: Law


STANDARD = Policy(
    payment=Days(severity="medium", days=30),
    liability=Rule(severity="critical"),
    termination=Days(severity="high", days=30),
    renewal=Rule(severity="high"),
    law=Law(severity="medium", jurisdiction="england_wales"),
)
PRESETS = {
    "standard": STANDARD,
    "flexible": STANDARD.model_copy(update={
        "payment": Days(severity="low", days=60),
        "termination": Days(severity="medium", days=15),
        "renewal": Rule(severity="low", required=False),
    }),
}


def version(rules):
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()


def snapshot(name, changes=None, base=None):
    rules = PRESETS[name].model_dump() if base is None else base
    updated = {key: {**rule, **(changes or {}).get(key, {})} for key, rule in rules.items()}
    if changes and changes.keys() - rules.keys():
        raise ValueError("Unknown rule")
    validated = Policy.model_validate(updated).model_dump()
    return {"name": name, "version": version(validated), "rules": validated}


JURISDICTIONS = {"england_wales": "England and Wales", "new_york": "New York", "delaware": "Delaware"}


def evaluate(topic, rule, fact):
    value = fact["value"]
    if value == "ambiguous":
        return "REQUIRES_HUMAN_REVIEW", fact["reason"]
    if value == "missing" and rule["required"]:
        return "MISSING_CLAUSE", "No matching provision after a full sample scan."
    if value == "unknown":
        return "INSUFFICIENT_EVIDENCE", fact["reason"]
    if not rule["required"]:
        return "COMPLIANT", "This requirement is disabled in the selected policy."
    if topic in ("payment", "termination"):
        limit = rule["days"]
        passed = value <= limit if topic == "payment" else value >= limit
        label = "maximum" if topic == "payment" else "minimum"
        reason = f"Observed {value} days against a {label} of {limit} days. " + fact["reason"]
    else:
        expected = {"liability": "capped", "renewal": "explicit"}.get(topic, rule.get("jurisdiction"))
        passed = value == expected
        if topic == "law":
            reason = f"The agreement selects the law of {JURISDICTIONS[value]}."
            reason += " This matches the policy." if passed else f" The policy requires {JURISDICTIONS[expected]}."
        elif topic == "liability":
            reason = ("The agreement limits liability as required." if passed
                      else "Liability is unlimited. The policy requires a cap.")
        else:
            reason = ("Renewal requires explicit consent, as required by policy." if passed
                      else "The agreement renews automatically. The policy requires explicit consent.")
    return ("COMPLIANT" if passed else "VIOLATION"), reason.strip()


def findings(policy, facts, provenance):
    rules = policy["rules"]
    suggestions = {
        "payment": f"Set a payment deadline of at most {rules['payment']['days']} days.",
        "termination": f"Require at least {rules['termination']['days']} days of written notice.",
        "liability": "Specify an aggregate cap and clarify exclusions.",
        "renewal": "Require express written consent before renewal.",
        "law": "Specify one governing jurisdiction matching " + JURISDICTIONS[rules["law"]["jurisdiction"]] + ".",
    }
    rows = []
    for topic, rule in rules.items():
        fact = facts[topic]
        status, explanation = evaluate(topic, rule, fact)
        rows.append({
            "rule": topic, "severity": rule["severity"], "status": status,
            "evidence": fact["evidence"], "explanation": explanation,
            "suggested_revision": "No change proposed." if status == "COMPLIANT" else suggestions[topic],
            "verification": fact["verification"], "semantic_support": "not_human_verified",
            "method": fact["method"], "prompt": provenance["prompt"],
            "model": provenance["model"] if fact["method"] == "gemini" else fact["method"],
        })
    return rows
