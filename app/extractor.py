"""Blind decision extraction through a local Ollama model.

Cypher sends only public discussion text to the model. It never sends a PEP,
design document, or maintainer answer key. Every proposed quote is verified
against the stored GitHub text before the decision can leave this module.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from app.evidence_guard import clean_alternatives, clean_text

STATUSES = ("accepted", "rejected", "deferred", "unresolved", "superseded")
NOT_FOUND = "not found"
PROMPT_VERSION = "cypher-blind-v4"
DEFAULT_MODEL = "gemma4:e2b"
DEFAULT_BASE_URL = "http://127.0.0.1:11434"
MAX_COMMENT_CHARS = 2000
MAX_CHUNK_CHARS = 8200


@dataclass
class OllamaConfig:
    model: str
    base_url: str
    timeout: int = 300

    @classmethod
    def from_env(cls) -> "OllamaConfig":
        return cls(
            model=os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
            base_url=os.environ.get("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/"),
            timeout=int(os.environ.get("OLLAMA_TIMEOUT", "300")),
        )

    @property
    def label(self) -> str:
        return "Ollama · %s" % self.model


SYSTEM_PROMPT = """You are Cypher's blind decision extractor. You see only public GitHub discussion text.
You do not see a PEP, design document, or maintainer answer key. Recover decisions from the text alone.

Return JSON only:
{"decisions": [{
  "title": "short, specific decision title",
  "reason": "one paragraph with the reason for the decision",
  "status": "accepted | rejected | deferred | unresolved | superseded",
  "alternatives": [{"option": "a rejected option", "reason_rejected": "why it was rejected"}],
  "quote": "verbatim quote from one comment or the thread body",
  "quote_comment_id": 123456,
  "author": "GitHub login of that source",
  "date": "YYYY-MM-DD of that source",
  "source_url": "HTML URL of that source"
}]}

Status meanings:
- accepted: agreed, approved, merged, or implemented.
- rejected: a proposal was considered and declined.
- deferred: explicitly postponed or delayed to a later time.
- unresolved: debated or still open with no final ruling.
- superseded: the text explicitly replaces or reverses an earlier ruling.

Strict rules:
1. Extract only real rulings. Skip questions with no answer, bug reports with no ruling, bot chatter,
   merge notices, housekeeping, and logistics that do not change the language or implementation.
   Never return two decisions with the same outcome. At most 2 decisions per chunk.
2. "alternatives" lists ONLY options that the text says were rejected, declined, dropped, or not chosen.
   Never list the accepted option as a rejected alternative. Example: "We chose A. B was rejected
   because it is slower." gives alternatives [{"option": "B", "reason_rejected": "it is slower"}].
   If no option was rejected, return []. Never write placeholder values such as "not found".
3. "quote" MUST be copied character-for-character from ONE comment or the thread body. Pick 12 to 45
   words that prove the ruling itself. Do not add ellipses, quotation marks, or corrections. Copy the
   exact comment id into "quote_comment_id". For the thread body, use null.
4. "author", "date", and "source_url" must come from the same source as the quote.
5. "reason" must be supported by the text. If the reason has no proof, omit that decision.
   Never write placeholder values such as "not found". Never guess. Never invent a quote.
"""


def _strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()


def available_models(config: Optional[OllamaConfig] = None) -> List[str]:
    config = config or OllamaConfig.from_env()
    try:
        with urllib.request.urlopen(config.base_url + "/api/tags", timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
        return [item.get("name", "") for item in data.get("models", []) if item.get("name")]
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
        return []


def model_available(config: Optional[OllamaConfig] = None) -> bool:
    config = config or OllamaConfig.from_env()
    return any(name == config.model or name.startswith(config.model) for name in available_models(config))


def _chat(config: OllamaConfig, messages: List[Dict[str, str]], max_tokens: int = 2600) -> str:
    payload = {
        "model": config.model,
        "messages": messages,
        "stream": False,
        "format": "json",
        "think": False,
        "options": {"temperature": 0.1, "num_predict": max_tokens, "num_ctx": 16384},
    }
    request = urllib.request.Request(
        config.base_url + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    last_error: Optional[Exception] = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=config.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            return _strip_thinking((data.get("message") or {}).get("content") or "")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
            last_error = exc
            if attempt == 0:
                time.sleep(1.5)
    raise RuntimeError(
        "Local Ollama request failed for %s at %s: %s" % (config.model, config.base_url, last_error)
    )


def parse_json_object(text: str) -> Dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except ValueError:
        pass
    start = cleaned.find("{")
    if start >= 0:
        try:
            value, _ = json.JSONDecoder().raw_decode(cleaned[start:])
            if isinstance(value, dict):
                return value
        except ValueError:
            pass
    raise ValueError("AI response was not valid JSON: %r" % text[:300])


def _comment_block(comment: Dict[str, Any], limit: int = MAX_COMMENT_CHARS) -> str:
    body = (comment.get("body") or "").strip()
    if len(body) > limit:
        body = body[:limit] + "\n[comment truncated]"
    return (
        "--- COMMENT id=%(id)s | author=%(author)s | date=%(date)s | url=%(url)s ---\n%(body)s"
        % {
            "id": comment.get("id"),
            "author": comment.get("author") or NOT_FOUND,
            "date": (comment.get("created_at") or "")[:10],
            "url": comment.get("html_url") or NOT_FOUND,
            "body": body,
        }
    )


def _chunks(thread: Dict[str, Any]) -> List[str]:
    comments = thread.get("comments") or []
    header = (
        "REPOSITORY: %s\nTOPIC: %s\nTHREAD: #%s %s\nKIND: %s\nSTATE: %s\nURL: %s\n"
        % (
            thread.get("repo") or NOT_FOUND,
            thread.get("topic") or NOT_FOUND,
            thread.get("number"),
            thread.get("title") or NOT_FOUND,
            thread.get("kind") or "issue",
            thread.get("state") or NOT_FOUND,
            thread.get("html_url") or NOT_FOUND,
        )
    )
    thread_body = (thread.get("body") or "").strip()
    if len(thread_body) > 1400:
        thread_body = thread_body[:1400] + "\n[body truncated]"
    if thread_body:
        header += "\nTHREAD BODY (you may quote this; use quote_comment_id=null):\n%s\n" % thread_body

    chunks: List[str] = []
    current: List[str] = []
    current_len = len(header)
    for comment in comments:
        block = _comment_block(comment)
        if current and current_len + len(block) > MAX_CHUNK_CHARS:
            chunks.append(header + "\n".join(current))
            current = []
            current_len = len(header)
        current.append(block)
        current_len += len(block) + 2
    if current:
        chunks.append(header + "\n".join(current))
    return chunks


def _normalize_with_map(text: str) -> Tuple[str, List[int]]:
    chars: List[str] = []
    positions: List[int] = []
    in_space = False
    for index, char in enumerate(text):
        if char.isspace():
            if chars and not in_space:
                chars.append(" ")
                positions.append(index)
                in_space = True
        else:
            chars.append(char)
            positions.append(index)
            in_space = False
    return "".join(chars), positions


def find_quote(body: str, quote: str) -> Optional[str]:
    """Return the exact substring of body that matches quote, or None."""
    if not body or not quote:
        return None
    candidate = quote.strip()
    if len(candidate) >= 2 and candidate[0] in "\"“" and candidate[-1] in "\"”":
        candidate = candidate[1:-1].strip()
    if not candidate or candidate.lower() == NOT_FOUND:
        return None
    direct = body.find(candidate)
    if direct >= 0:
        return body[direct:direct + len(candidate)]
    norm_body, positions = _normalize_with_map(body)
    norm_quote = " ".join(candidate.split())
    found = norm_body.find(norm_quote)
    if found < 0:
        return None
    start = positions[found]
    end = positions[found + len(norm_quote) - 1] + 1
    return body[start:end].strip()


def _clean_alternatives(value: Any, status: str, title: str = "") -> List[Dict[str, str]]:
    """Drop placeholder alternatives and the title-repeated-as-option artifact."""
    return clean_alternatives(value, title)


def _verify(raw: Dict[str, Any], thread: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    comments = [c for c in (thread.get("comments") or []) if c.get("body")]
    preferred: Optional[int] = None
    try:
        if raw.get("quote_comment_id") is not None:
            preferred = int(raw.get("quote_comment_id"))
    except (TypeError, ValueError):
        preferred = None

    ordered: List[Dict[str, Any]] = sorted(
        comments, key=lambda c: 0 if preferred is not None and c.get("id") == preferred else 1
    )
    ordered.append(
        {
            "id": None,
            "author": (thread.get("author") or {}).get("login") or NOT_FOUND,
            "created_at": thread.get("created_at") or "",
            "html_url": thread.get("html_url") or "",
            "body": thread.get("body") or "",
        }
    )
    quote_text = str(raw.get("quote") or "")
    for source in ordered:
        exact = find_quote(source.get("body") or "", quote_text)
        if not exact:
            continue
        title = clean_text(raw.get("title"))
        if not title:
            return None
        reason = clean_text(raw.get("reason"))
        if not reason:
            # Never store a placeholder reason as if it were real evidence.
            return None
        status = str(raw.get("status") or "").strip().lower()
        if status not in STATUSES:
            status = "unresolved"
        return {
            "thread_number": thread.get("number"),
            "title": title,
            "reason": reason,
            "status": status,
            "alternatives": _clean_alternatives(raw.get("alternatives"), status, title),
            "quote": exact,
            "quote_comment_id": source.get("id"),
            "author": source.get("author") or NOT_FOUND,
            "date": (source.get("created_at") or "")[:10] or NOT_FOUND,
            "source_url": source.get("html_url") or thread.get("html_url") or "",
            "verified": {
                "quote_found_in_source": True,
                "preferred_comment_matched": preferred is not None and source.get("id") == preferred,
                "source_type": "comment" if source.get("id") is not None else "thread_body",
            },
        }
    return None


def extract_thread(
    thread: Dict[str, Any], config: OllamaConfig, max_chunks: Optional[int] = None
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Extract verified decisions from one thread.

    Quotes that cannot be found in the real source are dropped, never repaired.
    """
    all_chunks = _chunks(thread)
    chunks = all_chunks[:max_chunks] if max_chunks is not None else all_chunks
    decisions: List[Dict[str, Any]] = []
    seen = set()
    stats: Dict[str, Any] = {
        "chunks_total": len(all_chunks),
        "chunks_used": len(chunks),
        "proposed": 0,
        "verified": 0,
        "dropped": 0,
    }
    for index, chunk in enumerate(chunks, start=1):
        prompt = "Read this thread chunk (%d of %d) and extract decisions.\n\n%s" % (
            index,
            len(chunks),
            chunk,
        )
        content = _chat(
            config,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        )
        try:
            parsed = parse_json_object(content)
        except ValueError:
            stats["dropped"] += 1
            continue
        raw_decisions = parsed.get("decisions")
        if not isinstance(raw_decisions, list):
            continue
        for raw in raw_decisions:
            if not isinstance(raw, dict):
                continue
            stats["proposed"] += 1
            verified = _verify(raw, thread)
            if not verified:
                stats["dropped"] += 1
                continue
            key = (verified["title"].lower(), verified["quote"].lower())
            if key in seen:
                continue
            seen.add(key)
            decisions.append(verified)
            stats["verified"] += 1
    return decisions, stats
