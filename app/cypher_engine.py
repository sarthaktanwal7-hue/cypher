"""Cypher analysis engine: GitHub fetch, blind local-AI recovery, seal, radar."""

import datetime as dt
import hashlib
import json
import math
import os
import re
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from app import cypher_db as db
from app.evidence_guard import clean_alternatives
from app.extractor import (
    NOT_FOUND,
    PROMPT_VERSION,
    STATUSES,
    OllamaConfig,
    extract_thread,
    model_available,
)

GITHUB_API = "https://api.github.com"
DEFAULT_MAX_THREADS = 4
MAX_TOTAL_AI_CHUNKS = 10
LIVE_MAX_COMMENTS = 34
LIVE_MAX_FILES = 12

STOPWORDS = {
    "a", "about", "after", "again", "all", "also", "an", "and", "any", "are", "as", "at", "be",
    "because", "been", "before", "being", "between", "both", "but", "by", "can", "could", "did",
    "do", "does", "doing", "done", "for", "from", "get", "gets", "github", "had", "has", "have",
    "having", "here", "how", "if", "in", "into", "is", "it", "its", "just", "like", "make",
    "may", "might", "more", "most", "much", "must", "need", "needs", "not", "now", "of", "on",
    "one", "only", "or", "other", "our", "out", "over", "own", "please", "same", "should", "so",
    "some", "such", "than", "that", "the", "their", "them", "then", "there", "these", "they",
    "this", "those", "through", "to", "too", "under", "up", "use", "used", "using", "very", "was",
    "we", "were", "what", "when", "where", "which", "while", "who", "why", "will", "with", "would",
    "you", "your", "new", "add", "added", "adding", "allow", "allows", "enable", "support", "for",
    "feature", "proposal", "propose", "proposed", "pr", "pull", "request", "issue", "code",
    "python", "cpython", "implementation", "implement", "implemented", "option", "options", "not",
}


class AnalysisError(Exception):
    """A user-facing problem with an analysis or GitHub request."""


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_repo_input(text: str) -> Tuple[str, str]:
    """Accept a GitHub URL, a git URL, or owner/repo. Return (owner/repo, URL)."""
    raw = (text or "").strip()
    if not raw:
        raise AnalysisError("Paste a GitHub repository URL, for example https://github.com/python/cpython.")
    patterns = [
        r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
        r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$",
    ]
    owner = name = None
    for pattern in patterns:
        match = re.search(pattern, raw)
        if match:
            owner, name = match.group(1), match.group(2)
            break
    if not owner or not name:
        raise AnalysisError("That does not look like a GitHub repo. Use a URL like https://github.com/owner/repo.")
    name = re.sub(r"\.git$", "", name)
    if not re.match(r"^[A-Za-z0-9_.-]+$", owner) or not re.match(r"^[A-Za-z0-9_.-]+$", name):
        raise AnalysisError("The repository name has characters Cypher cannot use.")
    slug = "%s/%s" % (owner, name)
    return slug, "https://github.com/" + slug


def github_get(path: str, params: Optional[Dict[str, Any]] = None) -> Any:
    url = GITHUB_API + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "cypher-decision-intelligence",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise AnalysisError(
                    "GitHub could not find that repository or pull request. It may be private, or the name is wrong. Cypher only reads public repos without a token."
                )
            if exc.code in (403, 429):
                reset = exc.headers.get("X-RateLimit-Reset")
                wait = ""
                if reset:
                    try:
                        seconds = max(0, int(reset) - int(time.time()))
                        wait = " Try again in about %d minute(s)." % max(1, math.ceil(seconds / 60))
                    except ValueError:
                        pass
                if attempt < 2 and exc.code == 429:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise AnalysisError(
                    "GitHub's public rate limit was reached. Wait a few minutes, or set GITHUB_TOKEN for a read-only token with a higher limit.%s" % wait
                )
            if exc.code == 422:
                detail = ""
                try:
                    body = json.loads(exc.read().decode("utf-8"))
                    parts = [str(body.get("message") or "")]
                    for item in body.get("errors") or []:
                        if isinstance(item, dict) and item.get("message"):
                            parts.append(str(item["message"]))
                    detail = " ".join(p for p in parts if p).strip()
                except (ValueError, AttributeError, OSError):
                    detail = ""
                if path.startswith("/search/"):
                    raise AnalysisError(
                        "GitHub could not search that repository. Check the repo URL and that the repo is public. "
                        "If GITHUB_TOKEN is set, it must allow public repositories: use a classic token with no scopes, "
                        "or a fine-grained token with public repository read access.%s"
                        % ((" GitHub said: " + detail) if detail else "")
                    )
                raise AnalysisError(
                    "GitHub rejected the request for %s.%s" % (path, (" " + detail) if detail else "")
                )
            if exc.code >= 500 and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise AnalysisError("GitHub returned error %s while reading %s. Try again shortly." % (exc.code, path))
        except (urllib.error.URLError, TimeoutError):
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise AnalysisError("Cypher could not reach GitHub. Check the network connection and try again.")
    raise AnalysisError("GitHub did not answer. Try again shortly.")


def _date_qualifier(date_from: Optional[str], date_to: Optional[str]) -> str:
    if date_from and date_to:
        return "created:%s..%s" % (date_from, date_to)
    if date_from:
        return "created:>=%s" % date_from
    if date_to:
        return "created:<=%s" % date_to
    return ""


def _search_candidates(repo: str, topic: str, date_from: Optional[str], date_to: Optional[str]) -> List[Dict[str, Any]]:
    clean_topic = re.sub(r'"', " ", topic).strip()
    date_q = _date_qualifier(date_from, date_to)
    queries = []
    if clean_topic:
        queries.append(('repo:%s "%s" %s' % (repo, clean_topic, date_q)).strip())
        if " " in clean_topic:
            queries.append(("repo:%s %s %s" % (repo, clean_topic, date_q)).strip())
    seen: Dict[int, Dict[str, Any]] = {}
    # GitHub now requires each search to name a result type. Search issues and
    # pull requests in separate calls, then merge the results.
    for query in queries:
        for kind_q in ("is:issue", "is:pull-request"):
            data = github_get(
                "/search/issues",
                {"q": (query + " " + kind_q).strip(), "sort": "comments", "order": "desc", "per_page": 30},
            )
            for item in data.get("items") or []:
                number = item.get("number")
                if not number:
                    continue
                kind = "pull_request" if kind_q == "is:pull-request" else "issue"
                seen[number] = {
                    "number": number,
                    "kind": kind,
                    "title": item.get("title") or "",
                    "comments": item.get("comments") or 0,
                    "created_at": item.get("created_at") or "",
                }
        if seen:
            break
    return sorted(seen.values(), key=lambda c: (-c["comments"], c["created_at"] and -int(c["created_at"][:4])))


def discover_threads(
    repo: str, topic: str, date_from: Optional[str], date_to: Optional[str], max_threads: int
) -> List[Dict[str, Any]]:
    candidates: List[Dict[str, Any]] = []
    if topic.strip():
        candidates = _search_candidates(repo, topic.strip(), date_from, date_to)
    else:
        items = github_get(
            "/repos/%s/issues" % repo, {"state": "all", "sort": "comments", "direction": "desc", "per_page": 60}
        )
        for item in items or []:
            created = (item.get("created_at") or "")[:10]
            if date_from and created < date_from:
                continue
            if date_to and created > date_to:
                continue
            candidates.append(
                {
                    "number": item.get("number"),
                    "kind": "pull_request" if "pull_request" in item else "issue",
                    "title": item.get("title") or "",
                    "comments": item.get("comments") or 0,
                    "created_at": item.get("created_at") or "",
                }
            )
        candidates.sort(key=lambda c: -c["comments"])
    if not candidates:
        raise AnalysisError(
            "No discussions matched. Try a broader topic, clear the date range, or leave the topic empty to use the most discussed threads."
        )
    issues = [c for c in candidates if c["kind"] == "issue"]
    pulls = [c for c in candidates if c["kind"] == "pull_request"]
    selected: List[Dict[str, Any]] = []
    while len(selected) < max_threads and (issues or pulls):
        if len(selected) % 2 == 0:
            selected.append((issues or pulls).pop(0))
        else:
            selected.append((pulls or issues).pop(0))
    return selected


def _normalize_comment(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("id"),
        "author": (item.get("user") or {}).get("login") or NOT_FOUND,
        "created_at": item.get("created_at") or "",
        "updated_at": item.get("updated_at") or "",
        "html_url": item.get("html_url") or "",
        "body": item.get("body") or "",
    }


def _sample_comments(comments: List[Dict[str, Any]], limit: int) -> List[Dict[str, Any]]:
    if len(comments) <= limit:
        return comments
    head = limit // 2
    tail = limit - head
    return comments[:head] + comments[-tail:]


def fetch_thread(repo: str, number: int, topic: str) -> Dict[str, Any]:
    issue = github_get("/repos/%s/issues/%d" % (repo, number))
    kind = "pull_request" if "pull_request" in issue else "issue"
    state = issue.get("state") or "unknown"
    if kind == "pull_request":
        pull = github_get("/repos/%s/pulls/%d" % (repo, number))
        state = "merged" if pull.get("merged_at") else state
    comments: List[Dict[str, Any]] = []
    page = 1
    while page <= 2:
        batch = github_get(
            "/repos/%s/issues/%d/comments" % (repo, number), {"per_page": 100, "page": page}
        )
        comments.extend(_normalize_comment(item) for item in batch or [])
        if len(batch or []) < 100:
            break
        page += 1
    comments = _sample_comments(comments, LIVE_MAX_COMMENTS)

    files: List[Dict[str, Any]] = []
    if kind == "pull_request":
        raw_files = github_get("/repos/%s/pulls/%d/files" % (repo, number), {"per_page": 100}) or []
        with_patch = []
        for item in raw_files:
            if not item.get("patch"):
                continue
            with_patch.append(
                {
                    "filename": item.get("filename") or "",
                    "status": item.get("status") or "",
                    "additions": item.get("additions") or 0,
                    "deletions": item.get("deletions") or 0,
                    "changes": item.get("changes") or 0,
                    "blob_url": item.get("blob_url") or "",
                    "raw_url": item.get("raw_url") or "",
                    "patch": (item.get("patch") or "")[:6000],
                }
            )
        with_patch.sort(key=lambda f: -(f.get("changes") or 0))
        files = with_patch[:LIVE_MAX_FILES]

    return {
        "repo": repo,
        "topic": topic,
        "number": issue.get("number"),
        "kind": kind,
        "title": issue.get("title") or "",
        "state": state,
        "author": {
            "login": (issue.get("user") or {}).get("login") or NOT_FOUND,
            "html_url": (issue.get("user") or {}).get("html_url") or "",
        },
        "created_at": issue.get("created_at") or "",
        "updated_at": issue.get("updated_at") or "",
        "html_url": issue.get("html_url") or "",
        "body": issue.get("body") or "",
        "comment_count": len(comments),
        "comments": comments,
        "files": files,
    }


def _tokens(text: str, keep_short: bool = False) -> List[str]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9_'-]*", (text or "").lower())
    out: List[str] = []
    for word in words:
        parts = [word]
        if "_" in word or "-" in word:
            parts = re.split(r"[_-]+", word)
        for part in parts:
            part = re.sub(r"'s$", "", part)
            if part.endswith("ies") and len(part) > 4:
                part = part[:-3] + "y"
            elif part.endswith("ing") and len(part) > 5:
                part = part[:-3]
            elif part.endswith("ed") and len(part) > 4:
                part = part[:-2]
            elif part.endswith("sses") and len(part) > 5:
                part = part[:-2]
            elif part.endswith(("ches", "shes", "xes", "zes")) and len(part) > 4:
                part = part[:-2]
            elif part.endswith("s") and not part.endswith("ss") and len(part) > 3:
                part = part[:-1]
            if part in STOPWORDS:
                continue
            if len(part) >= 3 or (keep_short and part in ("ast", "pep", "pr", "vm", "io", "db")):
                out.append(part)
    return out


def _patch_line(patch: str, terms: List[str]) -> Tuple[int, str, int]:
    """Find the new-file line number of a term in a unified diff."""
    lines = (patch or "").splitlines()
    new_line = 1
    lowered = [term.lower() for term in terms if term]
    for index, line in enumerate(lines):
        if line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            new_line = int(match.group(1)) if match else 1
            continue
        if line.startswith("---") or line.startswith("+++"):
            continue
        text = line[1:] if line[:1] in "+- " else line
        if line[:1] != "-" and any(term in text.lower() for term in lowered):
            context = []
            for follow in lines[index:min(len(lines), index + 5)]:
                if follow.startswith("@@") or follow.startswith("-"):
                    continue
                context.append(follow[1:] if follow[:1] in "+ " else follow)
            return new_line, "\n".join(context)[:420], index
        if not line.startswith("-"):
            new_line += 1
    return 0, "", -1


def choose_code_anchor(decision: Dict[str, Any], thread: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Link a decision to the changed PR file and line that best match its words."""
    files = [f for f in (thread.get("files") or []) if f.get("patch")]
    if not files:
        return None
    tokens = _tokens(decision.get("title", "") + " " + decision.get("reason", ""))
    if not tokens:
        return None
    unique = sorted(set(tokens), key=lambda t: (-len(t), t))
    best: Optional[Tuple[int, Dict[str, Any], List[str]]] = None
    for item in files:
        name = (item.get("filename") or "").lower()
        patch = (item.get("patch") or "").lower()
        matched = []
        for token in unique:
            if token in name or token in patch:
                matched.append(token)
        if not matched:
            continue
        name_hits = sum(1 for token in matched if token in name)
        score = len(matched) + name_hits * 3 + (1 if "test" not in name else 0)
        if best is None or score > best[0]:
            best = (score, item, matched)
    if not best or best[0] < 3:
        return None
    _, item, matched = best
    line, snippet, _ = _patch_line(item.get("patch") or "", matched[:8])
    if not line:
        return None
    blob = item.get("blob_url") or ""
    if not blob and item.get("filename"):
        blob = "https://github.com/%s/blob/HEAD/%s" % (thread.get("repo") or "", item["filename"])
    return {
        "filename": item.get("filename") or NOT_FOUND,
        "line": line,
        "url": (blob + "#L%d" % line) if blob else "",
        "snippet": snippet,
        "matched_terms": matched[:6],
        "changes": item.get("changes") or 0,
        "additions": item.get("additions") or 0,
        "deletions": item.get("deletions") or 0,
        "blob_url": blob,
    }


def _has_real_alternative(alternatives: List[Dict[str, str]]) -> bool:
    return any((alt.get("option") or "").strip().lower() not in ("", NOT_FOUND) for alt in alternatives or [])


def assess_decision(
    decision: Dict[str, Any], thread: Dict[str, Any], anchor: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    """Evidence verifier gate and confidence score. Never raises confidence without a source match."""
    verified = decision.get("verified") or {}
    gates: List[Dict[str, Any]] = []
    score = 0.20

    quote_ok = bool(verified.get("quote_found_in_source"))
    gates.append({"name": "Exact quote in source", "passed": quote_ok, "required": True,
                  "detail": "Quote is an exact substring of the GitHub comment or thread body." if quote_ok else "Quote was not found."})
    if quote_ok:
        score += 0.35

    link_ok = (decision.get("source_url") or "").startswith("https://github.com/")
    gates.append({"name": "GitHub source link", "passed": link_ok, "required": True,
                  "detail": "Source URL points to GitHub." if link_ok else "Source URL is missing."})
    if link_ok:
        score += 0.10

    author_ok = bool(decision.get("author")) and decision.get("author") != NOT_FOUND
    gates.append({"name": "Author and date from source", "passed": author_ok, "required": True,
                  "detail": "Copied from the matched GitHub comment." if author_ok else "Author not found."})
    if author_ok:
        score += 0.10

    preferred_ok = bool(verified.get("preferred_comment_matched"))
    gates.append({"name": "Model comment id matched", "passed": preferred_ok, "required": False,
                  "detail": "The comment id named by the model contains the quote." if preferred_ok else "Quote was found, but in another comment or the thread body."})
    score += 0.10 if preferred_ok else (0.05 if quote_ok else 0)

    alternatives_ok = _has_real_alternative(decision.get("alternatives") or [])
    gates.append({"name": "Alternatives grounded", "passed": alternatives_ok, "required": False,
                  "detail": "At least one rejected option is recorded." if alternatives_ok else "No rejected option was found in the text."})
    if alternatives_ok:
        score += 0.05

    state = decision.get("status")
    thread_state = thread.get("state") or ""
    state_ok = (
        (state == "accepted" and thread_state in ("merged", "closed"))
        or (state == "unresolved" and thread_state in ("open", "unknown"))
        or (state in ("rejected", "superseded", "deferred") and thread_state in ("closed", "merged", "open"))
    )
    gates.append({"name": "Thread state signal", "passed": state_ok, "required": False,
                  "detail": "Thread state (%s) fits the decision state." % thread_state if state_ok else "Thread state (%s) does not directly confirm the decision state." % thread_state})
    if state_ok:
        score += 0.05

    gates.append({"name": "Code anchor", "passed": bool(anchor), "required": False,
                  "detail": ("Linked to %s line %s." % (anchor.get("filename"), anchor.get("line"))) if anchor else "No changed code line matched this ruling."})
    if anchor:
        score += 0.05

    score = round(min(0.98, score), 2)
    label = "high" if score >= 0.8 else ("medium" if score >= 0.6 else "low")
    return {
        "score": score,
        "label": label,
        "gates": gates,
        "verified": quote_ok and link_ok and author_ok,
        "method": "Evidence gates only. No semantic judge and no embeddings.",
    }


def blind_input(threads: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The exact text the blind model is allowed to see (no files, no PEP, no answers)."""
    return {
        "threads": [
            {
                "number": t.get("number"),
                "kind": t.get("kind"),
                "title": t.get("title"),
                "state": t.get("state"),
                "body": t.get("body"),
                "comments": [
                    {"id": c.get("id"), "author": c.get("author"), "date": c.get("created_at"), "body": c.get("body")}
                    for c in t.get("comments") or []
                ],
            }
            for t in threads
        ]
    }


def build_seal(
    repo: str,
    topic: str,
    date_from: Optional[str],
    date_to: Optional[str],
    model: str,
    prompt_version: str,
    run_seed: int,
    threads: List[Dict[str, Any]],
    decisions: List[Dict[str, Any]],
    sealed_at: str,
) -> Tuple[str, str, Dict[str, Any]]:
    """Create a canonical blind-run record and its SHA-256 seal."""
    normalized = []
    for decision in sorted(decisions, key=lambda d: (d.get("thread_number") or 0, d.get("title") or "", d.get("quote") or "")):
        normalized.append(
            {
                "thread_number": decision.get("thread_number"),
                "title": decision.get("title"),
                "reason": decision.get("reason"),
                "status": decision.get("status"),
                "alternatives": decision.get("alternatives") or [],
                "quote": decision.get("quote"),
                "source_url": decision.get("source_url"),
                "author": decision.get("author"),
                "date": decision.get("date"),
            }
        )
    payload = {
        "schema": "cypher-blind-v1",
        "repo": repo,
        "topic": topic,
        "date_from": date_from,
        "date_to": date_to,
        "model": model,
        "prompt_version": prompt_version,
        "run_seed": run_seed,
        "input_sha256": sha256_text(canonical_json(blind_input(threads))),
        "decisions": normalized,
        "sealed_at": sealed_at,
        "blind": True,
        "note": "No PEP, design document, or maintainer answer key was given to the model.",
    }
    serialized = canonical_json(payload)
    return serialized, sha256_text(serialized), payload


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:36] or "repo"


def new_analysis_id(repo: str) -> str:
    return "%s-%s" % (_slug(repo), os.urandom(3).hex())


def _summary(repo: str, topic: str, decisions: List[Dict[str, Any]], threads: List[Dict[str, Any]], stats: Dict[str, Any]) -> str:
    counts = {status: 0 for status in STATUSES}
    for decision in decisions:
        counts[decision["status"]] = counts.get(decision["status"], 0) + 1
    scope = ('about "%s"' % topic) if topic else "from the most discussed threads"
    state_text = ", ".join("%d %s" % (counts[s], s) for s in STATUSES if counts[s])
    if not state_text:
        state_text = "no decisions passed the evidence gate"
    thread_count = stats.get("threads", len(threads))
    return (
        "Cypher read %d public discussion %s and %d comments from %s %s. "
        "The blind local model recovered %d evidence-backed %s: %s. "
        "Thread ranges cover the selected discussions, not every decision in the repository."
        % (
            thread_count,
            "thread" if thread_count == 1 else "threads",
            stats.get("comments", 0),
            repo,
            scope,
            len(decisions),
            "decision" if len(decisions) == 1 else "decisions",
            state_text,
        )
    )


def _apply_analysis(
    analysis_id: str,
    repo: str,
    repo_url: str,
    topic: str,
    date_from: Optional[str],
    date_to: Optional[str],
    threads: List[Dict[str, Any]],
    repo_info: Dict[str, Any],
    config: OllamaConfig,
    fetched_at: str,
    parent_id: Optional[str] = None,
    run_seed: Optional[int] = None,
) -> None:
    if not model_available(config):
        raise AnalysisError(
            "The local model %s is not ready in Ollama. Start Ollama and run: ollama pull %s" % (config.model, config.model)
        )
    count = len(threads)
    raw_decisions: List[Dict[str, Any]] = []
    seen = set()
    remaining_chunks = MAX_TOTAL_AI_CHUNKS
    total_stats: Dict[str, Any] = {"chunks_used": 0, "chunks_total": 0, "proposed": 0, "verified": 0, "dropped": 0}
    for index, thread in enumerate(threads, start=1):
        progress = 32 + int(38 * (index - 1) / max(1, count))
        db.update_job(
            analysis_id, "running", "Blind AI reading thread #%s (%d of %d)" % (thread.get("number"), index, count), progress
        )
        if remaining_chunks <= 0:
            continue
        decisions, stats = extract_thread(thread, config, max_chunks=min(3, remaining_chunks))
        remaining_chunks -= stats.get("chunks_used", 0)
        for key in total_stats:
            total_stats[key] += stats.get(key, 0)
        for decision in decisions:
            dedupe = (decision["title"].lower(), decision["quote"].lower())
            if dedupe in seen:
                continue
            seen.add(dedupe)
            raw_decisions.append(decision)

    db.update_job(analysis_id, "running", "Verifying evidence and linking code anchors", 76)
    final: List[Dict[str, Any]] = []
    for decision in raw_decisions:
        thread = next((t for t in threads if t.get("number") == decision["thread_number"]), {})
        anchor = choose_code_anchor(decision, thread)
        assessment = assess_decision(decision, thread, anchor)
        decision["code_anchor"] = anchor
        decision["confidence"] = assessment["score"]
        decision["confidence_label"] = assessment["label"]
        decision["verifier"] = {
            "score": assessment["score"],
            "label": assessment["label"],
            "gates": assessment["gates"],
            "method": assessment["method"],
            "verified": assessment["verified"],
        }
        if not assessment["verified"]:
            total_stats["dropped"] += 1
            continue
        decision["blind_recovered"] = True
        final.append(decision)

    db.update_job(analysis_id, "running", "Sealing the blind run and writing SQLite", 90)
    sealed_at = now_utc()
    run_seed = run_seed if run_seed is not None else int(os.urandom(4).hex(), 16) % 1000000
    payload, digest, _ = build_seal(repo, topic, date_from, date_to, config.model, PROMPT_VERSION, run_seed, threads, final, sealed_at)
    comment_count = sum(len(t.get("comments") or []) for t in threads)
    summary_stats = {"threads": len(threads), "comments": comment_count}
    analysis = {
        "id": analysis_id,
        "repo": repo,
        "repo_url": repo_url,
        "topic": topic,
        "date_from": date_from,
        "date_to": date_to,
        "created_at": now_utc(),
        "fetched_at": fetched_at,
        "model": config.model,
        "prompt_version": PROMPT_VERSION,
        "run_seed": run_seed,
        "max_threads": count,
        "blind_sealed_at": sealed_at,
        "blind_sha256": digest,
        "seal_payload": payload,
        "extractor": config.label,
        "summary": _summary(repo, topic, final, threads, summary_stats),
        "threads": threads,
        "decisions": final,
        "repo_info": {
            "full_name": repo_info.get("full_name") or repo,
            "description": repo_info.get("description") or "",
            "stars": repo_info.get("stargazers_count") or 0,
            "language": repo_info.get("language") or "",
            "html_url": repo_info.get("html_url") or repo_url,
            "default_branch": repo_info.get("default_branch") or "",
        },
        "is_demo": False,
        "parent_id": parent_id,
        "replay_stats": total_stats,
    }
    db.save_analysis(analysis)


def run_analysis_job(
    analysis_id: str,
    repo: str,
    repo_url: str,
    topic: str,
    date_from: Optional[str],
    date_to: Optional[str],
    max_threads: int,
    replay_raw: Optional[Dict[str, Any]] = None,
    parent_id: Optional[str] = None,
    run_seed: Optional[int] = None,
) -> None:
    """Background worker. Always leaves the job in complete or failed state."""
    config = OllamaConfig.from_env()
    try:
        fetched_at = now_utc()
        if replay_raw:
            db.update_job(analysis_id, "running", "Replaying the saved blind input", 18)
            threads = replay_raw.get("threads") or []
            repo_info = replay_raw.get("repo_info") or {}
        else:
            db.update_job(analysis_id, "running", "Reading repository metadata", 5)
            repo_info = github_get("/repos/%s" % repo)
            fetched_at = now_utc()
            db.update_job(analysis_id, "running", "Finding discussions on GitHub", 12)
            candidates = discover_threads(repo, topic, date_from, date_to, max_threads)
            numbers = [item["number"] for item in candidates]
            threads = []
            for index, number in enumerate(numbers):
                db.update_job(
                    analysis_id, "running", "Fetching thread #%s and its code changes (%d of %d)" % (number, index + 1, len(numbers)),
                    16 + int(16 * index / max(1, len(numbers))),
                )
                threads.append(fetch_thread(repo, number, topic))
        if not threads:
            raise AnalysisError("No discussion threads were available to read.")
        _apply_analysis(
            analysis_id, repo, repo_url, topic, date_from, date_to, threads, repo_info,
            config, fetched_at, parent_id=parent_id, run_seed=run_seed,
        )
    except AnalysisError as exc:
        db.update_job(analysis_id, "failed", "Stopped", 0, str(exc))
    except Exception as exc:  # keep the dashboard usable and put the cause in the job row
        traceback.print_exc()
        db.update_job(analysis_id, "failed", "Stopped", 0, "Analysis failed: %s" % exc)


def start_analysis_job(
    analysis_id: str,
    repo: str,
    repo_url: str,
    topic: str,
    date_from: Optional[str],
    date_to: Optional[str],
    max_threads: int,
    replay_raw: Optional[Dict[str, Any]] = None,
    parent_id: Optional[str] = None,
    run_seed: Optional[int] = None,
) -> threading.Thread:
    thread = threading.Thread(
        target=run_analysis_job,
        args=(analysis_id, repo, repo_url, topic, date_from, date_to, max_threads, replay_raw, parent_id, run_seed),
        daemon=True,
        name="cypher-" + analysis_id,
    )
    thread.start()
    return thread


# ----------------------------- Rejected-Idea Radar -----------------------------

def _weighted_terms(text: str) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for token in _tokens(text):
        out[token] = 1.0
    return out


def _proposal_terms(title: str, body: str) -> Dict[str, float]:
    weights: Dict[str, float] = {}
    for token in _tokens(title):
        weights[token] = max(weights.get(token, 0), 1.0)
    for token in _tokens(body):
        weights[token] = max(weights.get(token, 0), 0.6)
    return weights


def run_radar(analysis_id: str, title: str, body: str, pr_number: Optional[int] = None) -> Dict[str, Any]:
    analysis = db.get_analysis(analysis_id)
    if not analysis:
        raise AnalysisError("Analysis not found.")
    if analysis.get("status") != "complete":
        raise AnalysisError("Wait for the analysis to finish before using PR Radar.")
    proposal = {"title": (title or "").strip(), "body": (body or "").strip(), "source": "text", "url": ""}
    if pr_number:
        pr = github_get("/repos/%s/pulls/%d" % (analysis["repo"], int(pr_number)))
        # Strip HTML comments (PR templates, bot markers) so they do not dilute matching.
        clean_body = re.sub(r"<!--.*?-->", " ", pr.get("body") or "", flags=re.DOTALL).strip()
        proposal = {
            "title": pr.get("title") or "",
            "body": clean_body,
            "source": "github_pr",
            "pr_number": int(pr_number),
            "url": pr.get("html_url") or "",
            "state": "merged" if pr.get("merged_at") else pr.get("state") or "unknown",
            "author": (pr.get("user") or {}).get("login") or NOT_FOUND,
        }
    if not proposal["title"] and not proposal["body"]:
        raise AnalysisError("Add a proposal title or choose a pull request number first.")
    query = _proposal_terms(proposal["title"], proposal["body"])
    if not query:
        raise AnalysisError("The proposal needs a few more descriptive words so Cypher can compare it.")
    total_query = sum(query.values())

    decisions = db.list_decisions(analysis_id)
    docs = []
    for decision in decisions:
        for alt in clean_alternatives(decision.get("alternatives"), decision.get("title") or ""):
            option = alt["option"]
            reason = alt["reason_rejected"]
            doc_weights: Dict[str, float] = {}
            for token in _tokens(option):
                doc_weights[token] = 1.0
            for token in _tokens(reason):
                doc_weights[token] = max(doc_weights.get(token, 0), 0.55)
            for token in _tokens(decision["title"] + " " + (decision.get("reason") or "")):
                doc_weights[token] = max(doc_weights.get(token, 0), 0.32)
            docs.append((decision, option, reason, doc_weights))

    matches = []
    for decision, option, reason, doc_weights in docs:
        matched = [term for term in query if term in doc_weights]
        if not matched:
            continue
        score = sum(query[term] * doc_weights[term] for term in matched) / total_query
        matched.sort(key=lambda term: (-(query[term] * doc_weights[term]), term))
        status = decision["status"]
        if status in ("rejected", "superseded"):
            verdict, tone = "Previously rejected", "rejected"
            if status == "superseded":
                verdict, tone = "Previously superseded", "superseded"
        elif status == "unresolved":
            verdict, tone = "Open · not rejected", "unresolved"
        elif status == "deferred":
            verdict, tone = "Deferred · not rejected", "deferred"
        else:
            verdict, tone = "Related accepted decision", "accepted"
        matches.append(
            {
                "decision_id": decision["id"],
                "decision_title": decision["title"],
                "decision_status": status,
                "verdict": verdict,
                "tone": tone,
                "score": int(round(min(1.0, score * 1.35) * 100)),
                "raw_score": score,
                "option": option,
                "reason_rejected": reason,
                "matched_terms": matched[:8],
                "quote": decision["quote"],
                "author": decision["author"],
                "date": decision["date"],
                "source_url": decision["source_url"],
                "thread_number": decision["thread_number"],
                "thread_kind": decision.get("thread_kind") or "issue",
            }
        )
    matches.sort(key=lambda m: (-m["raw_score"], 0 if m["tone"] in ("rejected", "superseded") else 1, -m["decision_id"]))
    if matches:
        floor = max(0.12, matches[0]["raw_score"] * 0.45)
        matches = [m for m in matches if m["raw_score"] >= floor][:6]
    for match in matches:
        match.pop("raw_score", None)
    rejected_count = sum(1 for d, _, _, _ in docs if d["status"] in ("rejected", "superseded"))
    return {
        "proposal": {
            **proposal,
            "title": proposal["title"] or "Untitled proposal",
            "body_preview": " ".join(proposal["body"].split())[:360],
        },
        "matches": matches,
        "query_terms": sorted(query.keys())[:16],
        "searched_rejected_ideas": rejected_count,
        "searched_ideas_total": len(docs),
        "method": "Text matching with weighted terms. No embeddings. Rejected and superseded ideas rank first on ties.",
    }
