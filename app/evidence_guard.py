"""Guards for evidence text and GitHub source URLs.

No stored or rendered decision may show placeholder text (for example
"not found") as if it were real extracted reasoning. Every evidence link must
point to a real GitHub issue or pull request (optionally anchored to a comment).
"""

import re
from typing import Any, Dict, Iterable, List

PLACEHOLDER_TEXTS = {
    "not found",
    "n/a",
    "na",
    "todo",
    "tbd",
    "unknown",
    "null",
    "nil",
    "none",
    "-",
    "--",
    "...",
    "no reason",
    "no summary",
    "reason not found",
    "option not found",
    "not available",
    "not applicable",
}

GITHUB_EVIDENCE_RE = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/(issues|pull)/(\d+)(?:#issuecomment-(\d+))?$"
)


def _norm(value: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "").strip().lower())
    return text.strip(" .!?\u2026")


def is_placeholder(value: Any) -> bool:
    """True for empty text and known placeholder or error strings."""
    if value is None:
        return True
    raw = str(value).strip()
    if not raw:
        return True
    return _norm(raw) in PLACEHOLDER_TEXTS


def clean_text(value: Any) -> str:
    """Return real text, or an empty string when the value is a placeholder."""
    if is_placeholder(value):
        return ""
    return str(value).strip()


def _compare_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def clean_alternatives(value: Any, title: str = "") -> List[Dict[str, str]]:
    """Keep only rejected alternatives with real option and reason text.

    Drops placeholder entries, partial entries without a reason, and the
    common model error where the decision title is repeated as its own
    rejected alternative.
    """
    if not isinstance(value, list):
        return []
    title_key = _compare_key(title)
    cleaned: List[Dict[str, str]] = []
    for item in value:
        if isinstance(item, dict):
            option = clean_text(item.get("option"))
            reason = clean_text(item.get("reason_rejected") or item.get("reason"))
        else:
            continue
        if not option or not reason:
            continue
        if title_key and _compare_key(option) == title_key:
            continue
        entry = {"option": option, "reason_rejected": reason}
        if entry not in cleaned:
            cleaned.append(entry)
    return cleaned


def is_valid_github_evidence_url(url: Any) -> bool:
    return bool(GITHUB_EVIDENCE_RE.match(str(url or "").strip()))


def decision_problems(decision: Dict[str, Any]) -> List[str]:
    """List evidence integrity problems for one decision dict."""
    problems: List[str] = []
    for field in ("title", "reason", "quote"):
        value = decision.get(field)
        if is_placeholder(value):
            problems.append("%s is missing or a placeholder (%r)" % (field, value))
    alternatives = decision.get("alternatives") or []
    if isinstance(alternatives, str):
        alternatives = []
    for alt in alternatives:
        if not isinstance(alt, dict):
            problems.append("alternative entry is not an object: %r" % (alt,))
            continue
        for field in ("option", "reason_rejected"):
            if is_placeholder(alt.get(field)):
                problems.append("alternative %s is missing or a placeholder (%r)" % (field, alt.get(field)))
    url = decision.get("source_url") or decision.get("evidence_url")
    if not is_valid_github_evidence_url(url):
        problems.append("evidence URL is not a valid GitHub issue/PR/comment URL (%r)" % (url,))
    return problems


def validate_decisions(decisions: Iterable[Dict[str, Any]], context: str = "") -> List[str]:
    failures: List[str] = []
    for index, decision in enumerate(decisions):
        label = context or "decision %d" % index
        title = str(decision.get("title") or "")[:80]
        for problem in decision_problems(decision):
            failures.append("%s [%s]: %s" % (label, title, problem))
    return failures
