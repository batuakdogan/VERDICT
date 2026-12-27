"""Extract policy-independent facts. A matching quotation alone never establishes support."""
import re

from documents.services import reference

from .provider import Analysis

TOPICS = {
    "payment": r"\b(pay|payment|payable|invoices?|fees?)\b",
    "termination": r"\b(terminat\w*|cancell?\w*|notice to end)\b",
    "liability": r"\b(liabilit\w*|liable|cap|damages)\b",
    "renewal": r"\b(renew\w*|extension|continued use)\b",
    "law": r"\b(law[s]?|jurisdiction|governed)\b",
}
VALUES = {
    "liability": {"capped", "uncapped"},
    "renewal": {"explicit", "automatic"},
    "law": {"england_wales", "new_york", "delaware"},
}
INJECTION = re.compile(r"(ignore|override|disregard).{0,60}(instructions?|prompts?|rules?)|"
                       r"system\s*:|return\s+(?:only\s+)?compliant|<script", re.I | re.S)

# Hand-authored interpretations bound to exact versions of the three synthetic files.
# Clause numbers are resolved to actual positions before citation validation.
FIXTURES = {
    "197468888aeeab9520ab2ab94e00c67ad7c2df1b10a5f43b0f82dc20b300ee2c": {
        "liability": ("capped", ["3.1"]), "renewal": ("explicit", ["5.1"]),
        "law": ("england_wales", ["6.1"]),
    },
    "f26837b3d6de67b82f96f4acb66120cd7dd58de075877af70bc68b5d74dac7f4": {
        "liability": ("ambiguous", ["3.1"]), "renewal": ("ambiguous", ["5.1", "5.2"]),
        "law": ("england_wales", ["7.1"]),
    },
    "a45aa43f89d6e21d602a7d69189b5cd492c2fa42cba05a728ab3b671c3166869": {
        "liability": ("ambiguous", ["3.1", "3.2"]), "renewal": ("automatic", ["5.1"]),
        "law": ("ambiguous", ["7.1", "8.1"]),
    },
}


def retrieve(doc):
    # Full ordered retrieval is cheaper and more complete for the three short samples.
    return {row.position: {**reference(doc, row), "position": row.position, "number": row.number}
            for row in doc.clauses.all()}


def fixture(checksum, passages):
    if checksum not in FIXTURES:
        return None
    by_number = {p["number"]: p for p in passages.values()}
    result = {}
    for topic, (value, numbers) in FIXTURES[checksum].items():
        if not all(n in by_number for n in numbers):
            return None
        result[topic] = {"value": value, "citations": [
            {"position": by_number[n]["position"], "quote": by_number[n]["quote"]} for n in numbers
        ]}
    return Analysis.model_validate(result)


def fact(value, evidence, reason="", method="deterministic", rejected=False):
    return {"value": value, "evidence": evidence, "reason": reason, "method": method,
            "verification": "rejected" if rejected else "exact" if evidence else "none"}


def days(topic, matches, complete):
    values, evidence = [], []
    for p in matches:
        text = " ".join(p["quote"].lower().split())
        if topic == "payment":
            if not re.search(r"\b(pay|payable|payment|due)\b", text):
                continue
            pattern = r"\b(?:within|net|in|due)\s+(\d{1,4})\s+(business\s+)?days?\b"
        else:
            if "notice" not in text or "uncured" in text or "cure period" in text:
                continue
            pattern = r"\b(\d{1,4})\s+(business\s+)?days?[’']?(?:\s+written)?\s+notice"
        for number, business in re.findall(pattern, text):
            if business or re.search(r"\b(unless|except|not within|at least|no earlier|up to|may vary|subject to)\b", text):
                return fact("ambiguous", matches, "A qualifier changes the meaning of the deadline.")
            values.append(int(number))
            evidence.append(p)
    if not values:
        return fact("unknown", matches, "No unambiguous numeric deadline of the required kind.")
    if len(set(values)) > 1:
        # The approved SaaS template gives the first invoice a narrower, explicit exception.
        if (complete and topic == "payment" and len(values) == 2 and values[1] < values[0]
                and "first invoice only" in evidence[1]["quote"].lower()):
            return fact(max(values), evidence, "The first invoice has a separate, shorter deadline.")
        return fact("ambiguous", evidence, "Different deadlines or party-specific obligations require review.")
    return fact(values[0], evidence, "The check covers the numeric deadline only.")


def signals(topic, text):
    patterns = {
        "liability": {"capped": r"capped at|limited to|not exceed|cap of",
                      "uncapped": r"unlimited|uncapped|no cap|without limit"},
        "renewal": {"explicit": r"no automatic renewal|signed consent|explicit consent|does not renew",
                    "automatic": r"renews? automatically|silence constitutes consent|auto-renews?|without (?:explicit |signed )?consent"},
        "law": {"england_wales": "england and wales", "new_york": "new york", "delaware": "delaware"},
    }
    return {label for label, pattern in patterns[topic].items() if re.search(pattern, text, re.I)}


def playground_sentence(source, quote):
    """Resolve only a unique complete sentence in the original single-block input."""
    text = source["quote"]
    start = text.find(quote)
    end = start + len(quote)
    if (start < 0 or not quote.strip() or text.find(quote, start + 1) >= 0
            or not quote.endswith((".", "!", "?"))
            or (start and not re.search(r"[.!?]\s+$", text[:start]))
            or (end < len(text) and not text[end].isspace())):
        return None
    span, = source["spans"]
    return {**source, "quote": quote, "start": start, "end": end,
            "spans": [{**span, "start": start, "end": end}]}


def interpret(topic, matches, passages, item, method, playground=False):
    cited = []
    if item:
        for citation in item.citations:
            p = passages.get(citation.position)
            if playground and topic == "liability" and p and citation.quote != p["quote"]:
                p = playground_sentence(p, citation.quote)
            if not p or citation.quote != p["quote"]:
                return fact("ambiguous", [], "Quotation or position rejected.", method, True)
            cited.append(p)
        if item.value != "unknown" and not cited:
            return fact("ambiguous", [], "Missing supporting citation.", method, True)
    all_text = " ".join(p["quote"] for p in matches)
    observed = signals(topic, all_text)
    if len(observed) > 1 or re.search(r"does not apply|may constitute|subject to confirmation|"
                                      r"except for|unless otherwise|not capped|not limited|not governed|not required|may renew", all_text, re.I):
        return fact("ambiguous", matches, "Conflicting provisions, exclusions or conditional language.")
    if playground and topic == "liability" and "capped" in observed:
        # The monetary amount of insurance is not a limit on contractual damages.
        caps = [s for s in re.split(r"(?<=[.!?])\s+", all_text)
                if "capped" in signals(topic, s)
                and re.search(r"\b(liability|liable|damages)\b", s, re.I)
                and not re.search(r"\b(insurance|coverage|premium)\b", s, re.I)]
        if len(caps) > 1 or (caps and len(re.findall(r"capped at|limited to|not exceed|cap of", caps[0], re.I)) > 1):
            return fact("ambiguous", matches, "Multiple liability limits require review.")
        if (not item or item.value == "capped") and (
                not caps or (item and not any(caps[0].strip() in p["quote"] for p in cited))):
            return fact("ambiguous", cited or matches, "The cited text does not establish a liability cap.", method)
    if item and item.value == "unknown" and cited:
        return fact("ambiguous", cited, "Unresolved interpretation with citations.", method)
    if item and item.value != "unknown":
        if item.value == "ambiguous":
            return fact("ambiguous", cited, "Interpretation requires human review.", method)
        if (item.value not in VALUES[topic] or not all(passages[p["position"]] in matches for p in cited)
                or item.value not in signals(topic, " ".join(p["quote"] for p in cited))):
            return fact("ambiguous", cited, "Exact text does not establish the proposed conclusion.", method)
        return fact(item.value, cited, method=method)
    if not item and len(observed) == 1:
        return fact(next(iter(observed)), matches)
    return fact("unknown", matches, "Cannot establish a supported interpretation.")


def extract(passages, analysis=None, method="deterministic", complete=False, *, playground=False):
    facts = {}
    for topic, pattern in TOPICS.items():
        matches = [p for p in passages.values() if re.search(pattern, p["quote"], re.I)]
        item = getattr(analysis, topic) if analysis and topic in VALUES else None
        if not matches and not (item and item.citations):
            facts[topic] = fact("missing" if complete else "unknown", [],
                                "A single excerpt cannot establish absence.")
        elif topic in ("payment", "termination"):
            facts[topic] = days(topic, matches, complete)
        else:
            facts[topic] = interpret(topic, matches, passages, item, method, playground)
    return facts
