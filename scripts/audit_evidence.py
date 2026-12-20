#!/usr/bin/env python3
"""Audit every stored Evidence link and quote against live GitHub.

For each stored decision:
- Check that the GitHub issue/PR/comment URL resolves.
- Check that it does not redirect to a different page.
- Check that the exact stored quote appears in that comment or thread body.

Writes a JSON report to data/evidence_audit.json and exits non-zero if any
decision is flagged.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import cypher_db as db  # noqa: E402
from app.evidence_guard import GITHUB_EVIDENCE_RE, decision_problems  # noqa: E402
from app.extractor import find_quote  # noqa: E402

REPORT_PATH = ROOT / "data" / "evidence_audit.json"
GITHUB_API = "https://api.github.com"


def _api_get(path: str) -> Tuple[int, Optional[Dict[str, Any]], str, bool]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "cypher-evidence-audit",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(GITHUB_API + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, json.loads(response.read().decode("utf-8")), "", False
    except urllib.error.HTTPError as exc:
        rate_limited = exc.code in (403, 429) and exc.headers.get("X-RateLimit-Remaining") == "0"
        return exc.code, None, "HTTP %s%s" % (exc.code, " rate limit" if rate_limited else ""), rate_limited
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return 0, None, str(exc), False


def _html_resolves(url: str) -> str:
    """Fallback check when the GitHub API rate limit is reached: page resolves."""
    base = _base_url(url)
    request = urllib.request.Request(
        base, headers={"User-Agent": "Mozilla/5.0 cypher-evidence-audit", "Accept": "text/html"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            if response.status != 200:
                return "HTTP %s" % response.status
            final_url = response.geturl().split("#", 1)[0].rstrip("/")
            if final_url.lower() != base.lower():
                return "redirected to %s" % final_url
            return ""
    except urllib.error.HTTPError as exc:
        return "HTTP %s" % exc.code
    except (urllib.error.URLError, TimeoutError) as exc:
        return str(exc)


def _base_url(url: str) -> str:
    return url.split("#", 1)[0].rstrip("/")


def check_decision_online(
    decision: Dict[str, Any],
    cache: Dict[str, Dict[str, Any]],
    notes: Optional[List[str]] = None,
) -> List[str]:
    """Return flags for one decision. Uses cache keyed by source URL."""
    problems = list(decision_problems(decision))
    url = str(decision.get("source_url") or decision.get("evidence_url") or "").strip()
    match = GITHUB_EVIDENCE_RE.match(url)
    if not match:
        return problems
    owner, repo, kind, number, comment_id = match.groups()
    base = _base_url(url)
    if comment_id:
        endpoint = "/repos/%s/%s/issues/comments/%s" % (owner, repo, comment_id)
    else:
        endpoint = "/repos/%s/%s/issues/%s" % (owner, repo, number)

    if endpoint not in cache:
        status, payload, error, rate_limited = _api_get(endpoint)
        cache[endpoint] = {"status": status, "payload": payload, "error": error, "rate_limited": rate_limited}
    entry = cache[endpoint]
    payload = entry.get("payload")
    if entry["status"] != 200 or not isinstance(payload, dict):
        if entry.get("rate_limited"):
            html_error = _html_resolves(url)
            if html_error:
                problems.append("evidence URL does not resolve (%s)" % html_error)
            elif notes is not None:
                notes.append("GitHub API rate limit reached; URL resolved, but live quote check was skipped")
            return problems
        problems.append("evidence URL does not resolve (%s %s)" % (endpoint, entry.get("error") or entry["status"]))
        return problems

    html_url = str(payload.get("html_url") or "")
    resolved_base = _base_url(html_url)
    if resolved_base.lower() != base.lower():
        problems.append("evidence URL resolves to a different page: %s" % (html_url or "unknown"))
    if comment_id:
        if str(payload.get("id") or "") != comment_id:
            problems.append("resolved comment id %s does not match URL comment id %s" % (payload.get("id"), comment_id))
    elif str(payload.get("number") or "") != number or (payload.get("pull_request") and kind == "pull_request" and "/pull/%s" % number not in html_url):
        problems.append("resolved issue/PR number does not match URL number %s" % number)

    body = str(payload.get("body") or "")
    quote = str(decision.get("quote") or "")
    if not quote or find_quote(body, quote) is None:
        problems.append("stored quote does not appear verbatim in the resolved GitHub source")
    return problems


def collect_decisions() -> List[Dict[str, Any]]:
    decisions: List[Dict[str, Any]] = []
    db_path, seed_path = db.paths()
    if db_path.exists():
        connection = db.connect(db_path)
        try:
            rows = connection.execute(
                "SELECT id, analysis_id, title, status, author, date, quote, source_url, reason, alternatives_json "
                "FROM decisions ORDER BY analysis_id, id"
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            decisions.append(
                {
                    "id": row["id"],
                    "analysis_id": row["analysis_id"],
                    "title": row["title"],
                    "status": row["status"],
                    "author": row["author"],
                    "date": row["date"],
                    "quote": row["quote"],
                    "source_url": row["source_url"],
                    "reason": row["reason"],
                    "alternatives": json.loads(row["alternatives_json"] or "[]"),
                }
            )
    elif seed_path.exists():
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        for index, item in enumerate(seed.get("decisions") or [], start=1):
            entry = dict(item)
            entry["id"] = index
            entry["analysis_id"] = seed.get("id") or "seed"
            decisions.append(entry)
    return decisions


def audit() -> Dict[str, Any]:
    decisions = collect_decisions()
    cache: Dict[str, Dict[str, Any]] = {}
    flagged = []
    checked = []
    skipped = 0
    for decision in decisions:
        notes: List[str] = []
        flags = check_decision_online(decision, cache, notes)
        if notes:
            skipped += 1
        row = {
            "analysis_id": decision["analysis_id"],
            "decision_id": decision["id"],
            "title": decision["title"],
            "status": decision["status"],
            "source_url": decision["source_url"],
            "ok": not flags,
            "flags": flags,
            "notes": notes,
        }
        checked.append(row)
        if flags:
            flagged.append(row)
            print("FLAG %s/%s %r (%s)" % (row["analysis_id"], row["decision_id"], row["title"], row["source_url"]))
            for flag in flags:
                print("     - %s" % flag)
    report = {
        "checked": len(checked),
        "flagged": len(flagged),
        "urls_checked": len(cache),
        "live_quote_checks_skipped": skipped,
        "decisions": checked,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Audited %d stored decisions across %d unique GitHub URLs." % (len(checked), len(cache)))
    print("Flagged decisions: %d. Live quote checks skipped: %d. Report: %s" % (len(flagged), skipped, REPORT_PATH))
    return report


if __name__ == "__main__":
    result = audit()
    sys.exit(1 if result["flagged"] else 0)
