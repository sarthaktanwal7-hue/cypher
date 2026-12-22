"""Cypher's SQLite store: analyses, decisions, evidence, and dashboard queries."""

import hashlib
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.evidence_guard import clean_alternatives, clean_text, decision_problems

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "cypher.db"
DEFAULT_SEED = ROOT / "data" / "cypher_seed.json"


def paths():
    db_path = Path(os.environ.get("CYPHER_DB", str(DEFAULT_DB)))
    seed_path = Path(os.environ.get("CYPHER_SEED", str(DEFAULT_SEED)))
    return db_path, seed_path


def connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or paths()[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _loads(value: Any, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS analyses (
    id TEXT PRIMARY KEY,
    repo TEXT NOT NULL,
    repo_url TEXT,
    topic TEXT,
    date_from TEXT,
    date_to TEXT,
    status TEXT NOT NULL,
    stage TEXT,
    progress INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    created_at TEXT NOT NULL,
    fetched_at TEXT,
    model TEXT,
    prompt_version TEXT,
    run_seed INTEGER,
    max_threads INTEGER,
    blind_sealed_at TEXT,
    blind_sha256 TEXT,
    seal_payload TEXT,
    extractor TEXT,
    summary TEXT,
    raw_json TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    parent_id TEXT
);
CREATE TABLE IF NOT EXISTS threads (
    analysis_id TEXT NOT NULL,
    number INTEGER NOT NULL,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    state TEXT NOT NULL,
    author TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    html_url TEXT,
    body TEXT,
    comment_count INTEGER NOT NULL,
    files_json TEXT,
    PRIMARY KEY (analysis_id, number)
);
CREATE TABLE IF NOT EXISTS comments (
    analysis_id TEXT NOT NULL,
    id INTEGER NOT NULL,
    thread_number INTEGER NOT NULL,
    author TEXT NOT NULL,
    created_at TEXT,
    updated_at TEXT,
    html_url TEXT,
    body TEXT,
    PRIMARY KEY (analysis_id, id)
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id TEXT NOT NULL,
    thread_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    alternatives_json TEXT NOT NULL,
    quote TEXT NOT NULL,
    quote_comment_id INTEGER,
    author TEXT NOT NULL,
    date TEXT NOT NULL,
    source_url TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0,
    confidence_label TEXT NOT NULL DEFAULT 'low',
    verifier_json TEXT,
    blind_recovered INTEGER NOT NULL DEFAULT 1,
    supersedes INTEGER,
    superseded_by INTEGER,
    adjusts INTEGER,
    adjusted_by INTEGER,
    adjusted_later INTEGER NOT NULL DEFAULT 0,
    undone_later INTEGER NOT NULL DEFAULT 0,
    lifecycle_note TEXT,
    lifecycle_json TEXT,
    code_anchor_json TEXT,
    position INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_decisions_analysis ON decisions(analysis_id);
CREATE INDEX IF NOT EXISTS idx_decisions_status ON decisions(analysis_id, status);
CREATE INDEX IF NOT EXISTS idx_threads_analysis ON threads(analysis_id);
CREATE INDEX IF NOT EXISTS idx_comments_analysis ON comments(analysis_id, thread_number);
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE TABLE IF NOT EXISTS password_resets (
    email TEXT PRIMARY KEY,
    code_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
"""


def init_db(db_path: Optional[Path] = None, seed_path: Optional[Path] = None, force: bool = False) -> None:
    default_db, default_seed = paths()
    db_path = db_path or default_db
    seed_path = seed_path or default_seed
    connection = connect(db_path)
    try:
        connection.executescript(SCHEMA)
        connection.execute(
            "UPDATE analyses SET status='failed', error=?, stage='Interrupted' WHERE status IN ('queued','running')",
            ("The server restarted before this analysis finished. Run it again.",),
        )
        connection.commit()
        if seed_path.exists():
            stamp = "%.6f:%d" % (seed_path.stat().st_mtime, seed_path.stat().st_size)
            row = connection.execute("SELECT value FROM meta WHERE key='seed_stamp'").fetchone()
            existing = connection.execute(
                "SELECT id FROM analyses WHERE id=?", (_seed_id(seed_path),)
            ).fetchone()
            if force or not row or row["value"] != stamp or not existing:
                seed = json.loads(seed_path.read_text(encoding="utf-8"))
                save_analysis(seed, db_path=db_path, replace=True)
                connection.execute(
                    "INSERT INTO meta(key, value) VALUES('seed_stamp', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (stamp,),
                )
                connection.commit()
        sanitize_stored_evidence(db_path=db_path)
    finally:
        connection.close()


def sanitize_stored_evidence(db_path: Optional[Path] = None) -> None:
    """Remove placeholder evidence text from stored decisions and their seals.

    Existing analyses may contain "not found" sentinel values from older
    extractor runs. Clean those rows, then re-seal the cleaned payload so the
    stored record and decisions stay consistent.
    """
    connection = connect(db_path)
    try:
        rows = connection.execute(
            "SELECT id, analysis_id, title, reason, alternatives_json FROM decisions"
        ).fetchall()
        touched = set()
        for row in rows:
            reason = clean_text(row["reason"])
            alternatives = clean_alternatives(_loads(row["alternatives_json"], []), row["title"])
            alternatives_json = _dumps(alternatives)
            if reason != row["reason"] or alternatives_json != row["alternatives_json"]:
                connection.execute(
                    "UPDATE decisions SET reason=?, alternatives_json=? WHERE id=?",
                    (reason, alternatives_json, row["id"]),
                )
                touched.add(row["analysis_id"])
        for analysis_id in touched:
            row = connection.execute(
                "SELECT seal_payload, blind_sha256 FROM analyses WHERE id=?", (analysis_id,)
            ).fetchone()
            if not row or not row["seal_payload"]:
                continue
            try:
                payload = json.loads(row["seal_payload"])
            except (TypeError, ValueError):
                continue
            if not isinstance(payload, dict) or not isinstance(payload.get("decisions"), list):
                continue
            for decision in payload["decisions"]:
                if not isinstance(decision, dict):
                    continue
                decision["reason"] = clean_text(decision.get("reason"))
                decision["alternatives"] = clean_alternatives(
                    decision.get("alternatives"), decision.get("title") or ""
                )
            serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
            connection.execute(
                "UPDATE analyses SET seal_payload=?, blind_sha256=? WHERE id=?",
                (serialized, digest, analysis_id),
            )
        connection.commit()
    finally:
        connection.close()


def validate_stored_evidence(db_path: Optional[Path] = None) -> None:
    """Fail loudly at startup if any stored decision has bad evidence text or URL."""
    connection = connect(db_path)
    try:
        rows = connection.execute(
            "SELECT id, analysis_id, title, reason, status, alternatives_json, quote, source_url FROM decisions"
        ).fetchall()
    finally:
        connection.close()
    failures: List[str] = []
    for row in rows:
        decision = {
            "title": row["title"],
            "reason": row["reason"],
            "quote": row["quote"],
            "alternatives": _loads(row["alternatives_json"], []),
            "source_url": row["source_url"],
        }
        for problem in decision_problems(decision):
            failures.append(
                "%s decision %s (%s): %s" % (row["analysis_id"], row["id"], row["title"], problem)
            )
    if failures:
        raise RuntimeError(
            "Stored decision evidence failed validation:\n  - " + "\n  - ".join(failures)
        )


def _seed_id(seed_path: Path) -> str:
    try:
        return json.loads(seed_path.read_text(encoding="utf-8")).get("id") or "cpython-match"
    except (OSError, ValueError):
        return "cpython-match"


def update_job(
    analysis_id: str,
    status: str,
    stage: str,
    progress: int,
    error: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    connection = connect(db_path)
    try:
        connection.execute(
            "UPDATE analyses SET status=?, stage=?, progress=?, error=? WHERE id=?",
            (status, stage, max(0, min(100, int(progress))), error, analysis_id),
        )
        connection.commit()
    finally:
        connection.close()


def create_placeholder(
    analysis_id: str,
    repo: str,
    repo_url: str,
    topic: str,
    date_from: Optional[str],
    date_to: Optional[str],
    max_threads: int,
    model: str,
    created_at: str,
    parent_id: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    connection = connect(db_path)
    try:
        connection.execute(
            """INSERT INTO analyses
            (id, repo, repo_url, topic, date_from, date_to, status, stage, progress, created_at,
             model, max_threads, parent_id, is_demo)
            VALUES (?, ?, ?, ?, ?, ?, 'queued', 'Queued', 0, ?, ?, ?, ?, 0)""",
            (analysis_id, repo, repo_url, topic, date_from, date_to, created_at, model, max_threads, parent_id),
        )
        connection.commit()
    finally:
        connection.close()


def save_analysis(analysis: Dict[str, Any], db_path: Optional[Path] = None, replace: bool = False) -> None:
    """Insert a complete analysis. Existing placeholder rows are updated in place."""
    connection = connect(db_path)
    try:
        existing = connection.execute("SELECT id FROM analyses WHERE id=?", (analysis["id"],)).fetchone()
        if existing:
            if not replace and not analysis.get("_is_placeholder_update"):
                connection.execute("DELETE FROM decisions WHERE analysis_id=?", (analysis["id"],))
                connection.execute("DELETE FROM comments WHERE analysis_id=?", (analysis["id"],))
                connection.execute("DELETE FROM threads WHERE analysis_id=?", (analysis["id"],))
            elif replace:
                connection.execute("DELETE FROM decisions WHERE analysis_id=?", (analysis["id"],))
                connection.execute("DELETE FROM comments WHERE analysis_id=?", (analysis["id"],))
                connection.execute("DELETE FROM threads WHERE analysis_id=?", (analysis["id"],))
                connection.execute("DELETE FROM analyses WHERE id=?", (analysis["id"],))
                existing = None

        row = {
            "id": analysis["id"],
            "repo": analysis["repo"],
            "repo_url": analysis.get("repo_url") or ("https://github.com/" + analysis["repo"]),
            "topic": analysis.get("topic") or "",
            "date_from": analysis.get("date_from"),
            "date_to": analysis.get("date_to"),
            "status": "complete",
            "stage": "Complete",
            "progress": 100,
            "error": None,
            "created_at": analysis.get("created_at") or analysis.get("sealed_at") or "",
            "fetched_at": analysis.get("fetched_at"),
            "model": analysis.get("model"),
            "prompt_version": analysis.get("prompt_version"),
            "run_seed": analysis.get("run_seed"),
            "max_threads": analysis.get("max_threads"),
            "blind_sealed_at": analysis.get("blind_sealed_at"),
            "blind_sha256": analysis.get("blind_sha256"),
            "seal_payload": analysis.get("seal_payload"),
            "extractor": analysis.get("extractor") or analysis.get("model"),
            "summary": analysis.get("summary") or "",
            "raw_json": _dumps({"repo_info": analysis.get("repo_info") or {}, "threads": analysis.get("threads") or []}),
            "is_demo": 1 if analysis.get("is_demo") else 0,
            "parent_id": analysis.get("parent_id"),
        }
        columns = list(row.keys())
        if existing:
            connection.execute(
                "UPDATE analyses SET %s WHERE id=?" % ", ".join("%s=?" % key for key in columns if key != "id"),
                [row[key] for key in columns if key != "id"] + [analysis["id"]],
            )
        else:
            connection.execute(
                "INSERT INTO analyses(%s) VALUES(%s)" % (", ".join(columns), ", ".join("?" for _ in columns)),
                [row[key] for key in columns],
            )

        for thread in analysis.get("threads") or []:
            comments = thread.get("comments") or []
            connection.execute(
                """INSERT OR REPLACE INTO threads
                (analysis_id, number, kind, title, state, author, created_at, updated_at, html_url, body, comment_count, files_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    analysis["id"],
                    thread.get("number"),
                    thread.get("kind") or "issue",
                    thread.get("title") or "not found",
                    thread.get("state") or "unknown",
                    (thread.get("author") or {}).get("login") or "not found",
                    thread.get("created_at"),
                    thread.get("updated_at"),
                    thread.get("html_url") or "",
                    thread.get("body") or "",
                    len(comments),
                    _dumps(thread.get("files") or []),
                ),
            )
            connection.executemany(
                """INSERT OR REPLACE INTO comments
                (analysis_id, id, thread_number, author, created_at, updated_at, html_url, body)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        analysis["id"],
                        c.get("id"),
                        thread.get("number"),
                        c.get("author") or "not found",
                        c.get("created_at"),
                        c.get("updated_at"),
                        c.get("html_url") or "",
                        c.get("body") or "",
                    )
                    for c in comments
                    if c.get("id") is not None
                ],
            )

        key_to_id: Dict[str, int] = {}
        for position, decision in enumerate(analysis.get("decisions") or []):
            cursor = connection.execute(
                """INSERT INTO decisions
                (analysis_id, thread_number, title, reason, status, alternatives_json, quote, quote_comment_id,
                 author, date, source_url, confidence, confidence_label, verifier_json, blind_recovered,
                 adjusted_later, undone_later, lifecycle_note, lifecycle_json, code_anchor_json, position)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    analysis["id"],
                    decision.get("thread_number"),
                    decision.get("title") or "",
                    clean_text(decision.get("reason")),
                    decision.get("status") or "unresolved",
                    _dumps(clean_alternatives(decision.get("alternatives"), decision.get("title") or "")),
                    decision.get("quote") or "not found",
                    decision.get("quote_comment_id"),
                    decision.get("author") or "not found",
                    decision.get("date") or "not found",
                    decision.get("source_url") or "",
                    float(decision.get("confidence") or 0.5),
                    decision.get("confidence_label") or "medium",
                    _dumps(decision.get("verifier") or {}),
                    0 if decision.get("blind_recovered") is False else 1,
                    1 if decision.get("adjusted_later") else 0,
                    1 if decision.get("undone_later") else 0,
                    decision.get("lifecycle_note") or "",
                    _dumps(decision.get("lifecycle_events") or []),
                    _dumps(decision.get("code_anchor")) if decision.get("code_anchor") else None,
                    position,
                ),
            )
            if decision.get("key"):
                key_to_id[decision["key"]] = cursor.lastrowid

        for decision in analysis.get("decisions") or []:
            if not decision.get("key") or decision["key"] not in key_to_id:
                continue
            current_id = key_to_id[decision["key"]]
            updates: Dict[str, Any] = {}
            superseded_by = key_to_id.get(decision.get("superseded_by_key") or "")
            if superseded_by:
                updates["superseded_by"] = superseded_by
            supersedes = key_to_id.get(decision.get("supersedes_key") or "")
            if supersedes:
                updates["supersedes"] = supersedes
            adjusts = key_to_id.get(decision.get("adjusts_key") or "")
            if adjusts:
                updates["adjusts"] = adjusts
                connection.execute(
                    "UPDATE decisions SET adjusted_by=?, adjusted_later=1 WHERE id=?", (current_id, adjusts)
                )
            if updates:
                connection.execute(
                    "UPDATE decisions SET %s WHERE id=?" % ", ".join("%s=?" % key for key in updates),
                    list(updates.values()) + [current_id],
                )
        connection.commit()
    finally:
        connection.close()


def _analysis_meta(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "repo": row["repo"],
        "repo_url": row["repo_url"],
        "topic": row["topic"] or "",
        "date_from": row["date_from"],
        "date_to": row["date_to"],
        "status": row["status"],
        "stage": row["stage"],
        "progress": row["progress"],
        "error": row["error"],
        "created_at": row["created_at"],
        "fetched_at": row["fetched_at"],
        "model": row["model"],
        "prompt_version": row["prompt_version"],
        "run_seed": row["run_seed"],
        "max_threads": row["max_threads"],
        "blind_sealed_at": row["blind_sealed_at"],
        "blind_sha256": row["blind_sha256"],
        "extractor": row["extractor"],
        "summary": row["summary"],
        "is_demo": bool(row["is_demo"]),
        "parent_id": row["parent_id"],
    }


def _stats(connection: sqlite3.Connection, analysis_id: str, fetched_at: Optional[str]) -> Dict[str, Any]:
    rows = connection.execute(
        "SELECT status, confidence, alternatives_json, quote, code_anchor_json FROM decisions WHERE analysis_id=?",
        (analysis_id,),
    ).fetchall()
    states = {status: 0 for status in ("accepted", "rejected", "deferred", "unresolved", "superseded")}
    alternatives = 0
    anchors = 0
    confidences = []
    for row in rows:
        states[row["status"]] = states.get(row["status"], 0) + 1
        confidences.append(float(row["confidence"] or 0))
        for alt in _loads(row["alternatives_json"], []):
            option = (alt.get("option") or "").strip().lower()
            if option and option != "not found":
                alternatives += 1
        if row["code_anchor_json"]:
            anchors += 1
    thread_count = connection.execute(
        "SELECT COUNT(*) AS n FROM threads WHERE analysis_id=?", (analysis_id,)
    ).fetchone()["n"]
    comment_count = connection.execute(
        "SELECT COUNT(*) AS n FROM comments WHERE analysis_id=?", (analysis_id,)
    ).fetchone()["n"]
    contributors = connection.execute(
        """SELECT COUNT(*) AS n FROM (
            SELECT author FROM comments WHERE analysis_id=? AND author NOT IN ('bedevere-bot','miss-islington','not found') AND author NOT LIKE '%[bot]'
            UNION
            SELECT author FROM threads WHERE analysis_id=? AND author NOT IN ('bedevere-bot','miss-islington','not found') AND author NOT LIKE '%[bot]'
        )""",
        (analysis_id, analysis_id),
    ).fetchone()["n"]
    edited = 0
    if fetched_at:
        edited = connection.execute(
            "SELECT COUNT(*) AS n FROM comments WHERE analysis_id=? AND updated_at IS NOT NULL AND updated_at > ?",
            (analysis_id, fetched_at),
        ).fetchone()["n"]
    lifecycle = {
        "adjusted_later": [
            {"id": r["id"], "title": r["title"], "date": r["date"], "status": r["status"], "note": r["lifecycle_note"] or ""}
            for r in connection.execute(
                "SELECT id, title, date, status, lifecycle_note FROM decisions WHERE analysis_id=? AND adjusted_later=1 ORDER BY date DESC",
                (analysis_id,),
            ).fetchall()
        ],
        "undone_later": [
            {"id": r["id"], "title": r["title"], "date": r["date"], "status": r["status"], "note": r["lifecycle_note"] or ""}
            for r in connection.execute(
                "SELECT id, title, date, status, lifecycle_note FROM decisions WHERE analysis_id=? AND undone_later=1 ORDER BY date DESC",
                (analysis_id,),
            ).fetchall()
        ],
    }
    pending = connection.execute(
        "SELECT COUNT(*) AS n FROM analyses WHERE repo=(SELECT repo FROM analyses WHERE id=?) AND status IN ('queued','running')",
        (analysis_id,),
    ).fetchone()["n"]
    return {
        "decisions": len(rows),
        "states": states,
        "rejected_ideas": alternatives,
        "code_anchors": anchors,
        "threads": thread_count,
        "comments": comment_count,
        "contributors": contributors,
        "edited_after_fetch": edited,
        "avg_confidence": round(sum(confidences) / len(confidences), 3) if confidences else 0,
        "lifecycle": lifecycle,
        "pending_analyses": pending,
    }


def get_analysis(analysis_id: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        row = connection.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
        if not row:
            return None
        result = _analysis_meta(row)
        if row["status"] == "complete":
            result["stats"] = _stats(connection, analysis_id, row["fetched_at"])
            top_rejected = connection.execute(
                """SELECT id, title, status, author, date, quote, source_url, alternatives_json, thread_number
                   FROM decisions WHERE analysis_id=? AND status IN ('rejected','superseded','unresolved')
                   ORDER BY CASE status WHEN 'rejected' THEN 0 WHEN 'superseded' THEN 1 ELSE 2 END, date DESC""",
                (analysis_id,),
            ).fetchall()
            ideas = []
            for item in top_rejected:
                for alt in clean_alternatives(_loads(item["alternatives_json"], []), item["title"]):
                    ideas.append(
                        {
                            "decision_id": item["id"],
                            "decision_title": item["title"],
                            "status": item["status"],
                            "option": alt["option"],
                            "reason_rejected": alt["reason_rejected"],
                            "quote": item["quote"],
                            "source_url": item["source_url"],
                            "author": item["author"],
                            "date": item["date"],
                            "thread_number": item["thread_number"],
                        }
                    )
            result["rejected_ideas"] = ideas[:8]
        return result
    finally:
        connection.close()


def list_analyses(limit: int = 8, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        rows = connection.execute(
            """SELECT a.id, a.repo, a.topic, a.created_at, a.model, a.is_demo,
                      (SELECT COUNT(*) FROM decisions d WHERE d.analysis_id=a.id) AS decision_count
               FROM analyses a WHERE a.status='complete' ORDER BY a.is_demo DESC, a.created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _row_to_decision(row: sqlite3.Row, with_thread: bool = True) -> Dict[str, Any]:
    item: Dict[str, Any] = {
        "id": row["id"],
        "analysis_id": row["analysis_id"],
        "thread_number": row["thread_number"],
        "title": row["title"],
        "reason": clean_text(row["reason"]),
        "status": row["status"],
        "alternatives": clean_alternatives(_loads(row["alternatives_json"], []), row["title"]),
        "quote": clean_text(row["quote"]),
        "quote_comment_id": row["quote_comment_id"],
        "author": row["author"],
        "date": row["date"],
        "source_url": row["source_url"],
        "confidence": row["confidence"],
        "confidence_label": row["confidence_label"],
        "blind_recovered": bool(row["blind_recovered"]),
        "code_anchor": _loads(row["code_anchor_json"], None),
        "adjusted_later": bool(row["adjusted_later"]),
        "undone_later": bool(row["undone_later"]),
        "lifecycle_note": row["lifecycle_note"] or "",
    }
    if with_thread and "thread_title" in row.keys():
        kind = row["thread_kind"] or "issue"
        item["thread_title"] = row["thread_title"]
        item["thread_kind"] = kind
        item["thread_kind_label"] = "Pull request" if kind == "pull_request" else "Issue"
        item["thread_state"] = row["thread_state"]
        item["thread_url"] = row["thread_url"]
    return item


def list_decisions(
    analysis_id: str, status: str = "all", query: str = "", db_path: Optional[Path] = None
) -> List[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        rows = connection.execute(
            """SELECT d.*, t.title AS thread_title, t.kind AS thread_kind, t.state AS thread_state, t.html_url AS thread_url
               FROM decisions d LEFT JOIN threads t ON t.analysis_id=d.analysis_id AND t.number=d.thread_number
               WHERE d.analysis_id=? ORDER BY d.date DESC, d.position ASC""",
            (analysis_id,),
        ).fetchall()
    finally:
        connection.close()
    items = [_row_to_decision(row) for row in rows]
    if status in ("accepted", "rejected", "deferred", "unresolved", "superseded"):
        items = [item for item in items if item["status"] == status]
    words = [word.lower() for word in query.split() if word.strip()]
    if words:
        def matches(item: Dict[str, Any]) -> bool:
            alternatives = " ".join(
                "%s %s" % (alt.get("option", ""), alt.get("reason_rejected", "")) for alt in item["alternatives"]
            )
            haystack = " ".join(
                [item["title"], item["reason"], item["quote"], item["author"], item["date"],
                 item.get("thread_title", ""), alternatives]
            ).lower()
            return all(word in haystack for word in words)

        items = [item for item in items if matches(item)]
    return items


def get_raw(analysis_id: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        row = connection.execute("SELECT raw_json FROM analyses WHERE id=?", (analysis_id,)).fetchone()
        if not row:
            return None
        return _loads(row["raw_json"], {"repo_info": {}, "threads": []})
    finally:
        connection.close()


def get_decision(analysis_id: str, decision_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        row = connection.execute(
            """SELECT d.*, t.title AS thread_title, t.kind AS thread_kind, t.state AS thread_state, t.html_url AS thread_url
               FROM decisions d LEFT JOIN threads t ON t.analysis_id=d.analysis_id AND t.number=d.thread_number
               WHERE d.analysis_id=? AND d.id=?""",
            (analysis_id, decision_id),
        ).fetchone()
        if not row:
            return None
        analysis = connection.execute(
            "SELECT fetched_at, raw_json FROM analyses WHERE id=?", (analysis_id,)
        ).fetchone()
        item = _row_to_decision(row)
        item["verifier"] = _loads(row["verifier_json"], {})
        item["lifecycle_events"] = _loads(row["lifecycle_json"], [])
        item["supersedes"] = row["supersedes"]
        item["superseded_by"] = row["superseded_by"]
        item["adjusts"] = row["adjusts"]
        item["adjusted_by"] = row["adjusted_by"]

        def linked(decision_ref: Optional[int]) -> Optional[Dict[str, Any]]:
            if not decision_ref:
                return None
            ref = connection.execute(
                "SELECT id, title, status, date, source_url FROM decisions WHERE analysis_id=? AND id=?",
                (analysis_id, decision_ref),
            ).fetchone()
            return dict(ref) if ref else None

        item["related"] = {
            "superseded_by": linked(row["superseded_by"]),
            "supersedes": linked(row["supersedes"]),
            "adjusted_by": linked(row["adjusted_by"]),
            "adjusts": linked(row["adjusts"]),
        }
    finally:
        connection.close()

    raw = _loads(analysis["raw_json"] if analysis else None, {"threads": []})
    thread = next((t for t in raw.get("threads", []) if t.get("number") == item["thread_number"]), None)
    fetched_at = analysis["fetched_at"] if analysis else None
    people_counter = Counter()
    evidence_comment = None
    if thread:
        people_counter[(thread.get("author") or {}).get("login") or "not found"] += 1
        for comment in thread.get("comments") or []:
            people_counter[comment.get("author") or "not found"] += 1
            if item["quote_comment_id"] is not None and comment.get("id") == item["quote_comment_id"]:
                evidence_comment = comment
    source_updated_at = None
    if evidence_comment:
        source_updated_at = evidence_comment.get("updated_at")
    elif thread:
        source_updated_at = thread.get("updated_at")
    item["edited_after_fetch"] = bool(
        source_updated_at and fetched_at and source_updated_at > fetched_at
    )
    item["source_updated_at"] = source_updated_at
    item["people"] = [
        {"login": login, "comments": count, "is_author": login == item["author"]}
        for login, count in people_counter.most_common(10)
    ]
    item["thread_people_count"] = len(people_counter)

    events = list(item.get("lifecycle_events") or [])
    if not events:
        events.append(
            {
                "date": item["date"],
                "label": "Decision recovered from %s by %s" % (
                    ("PR #%s" % item["thread_number"]) if item.get("thread_kind") == "pull_request" else ("issue #%s" % item["thread_number"]),
                    item["author"],
                ),
                "kind": "decision",
                "url": item["source_url"],
            }
        )
        if thread:
            events.append(
                {
                    "date": (thread.get("updated_at") or thread.get("created_at") or "")[:10],
                    "label": "Thread last updated (%s)" % ("merged" if thread.get("state") == "merged" else thread.get("state") or "unknown"),
                    "kind": "thread",
                    "url": thread.get("html_url") or item["source_url"],
                }
            )
    item["timeline"] = sorted(events, key=lambda event: event.get("date") or "")
    return item


def get_contributors(analysis_id: str, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    raw = get_raw(analysis_id, db_path) or {"threads": []}
    connections = connect(db_path)
    try:
        decision_authors = {
            row["author"]: row["n"]
            for row in connections.execute(
                "SELECT author, COUNT(*) AS n FROM decisions WHERE analysis_id=? GROUP BY author", (analysis_id,)
            ).fetchall()
        }
    finally:
        connections.close()
    stats: Dict[str, Dict[str, Any]] = {}

    def entry(login: str) -> Dict[str, Any]:
        if login not in stats:
            stats[login] = {
                "login": login,
                "html_url": "https://github.com/" + login,
                "comments": 0,
                "threads_started": 0,
                "decisions": decision_authors.get(login, 0),
                "first_seen": None,
                "last_seen": None,
            }
        return stats[login]

    for thread in raw.get("threads", []):
        author = (thread.get("author") or {}).get("login") or "not found"
        person = entry(author)
        person["threads_started"] += 1
        person["threads"] = person.get("threads", 0) + 1
        date = (thread.get("created_at") or "")[:10]
        person["first_seen"] = min(filter(None, [person["first_seen"], date])) if person["first_seen"] else date
        person["last_seen"] = max(filter(None, [person["last_seen"], date])) if person["last_seen"] else date
        for comment in thread.get("comments") or []:
            login = comment.get("author") or "not found"
            if login in ("not found",) or login.endswith("[bot]") or login in ("bedevere-bot", "miss-islington"):
                continue
            person = entry(login)
            person["comments"] += 1
            cdate = (comment.get("created_at") or "")[:10]
            person["first_seen"] = min(filter(None, [person["first_seen"], cdate])) if person["first_seen"] else cdate
            person["last_seen"] = max(filter(None, [person["last_seen"], cdate])) if person["last_seen"] else cdate
    people = []
    for person in stats.values():
        tags = []
        if person["decisions"]:
            tags.append("Decision author")
        if person["comments"] >= 5:
            tags.append("Top commenter")
        if person["threads_started"]:
            tags.append("Thread starter")
        if person["login"] == "not found":
            tags.append("Unknown")
        if not tags:
            tags.append("Participant")
        person["tags"] = tags
        people.append(person)
    people.sort(key=lambda p: (-p["decisions"], -p["comments"], p["login"].lower()))
    return people


def get_activity(
    analysis_id: str,
    kind: str = "all",
    query: str = "",
    order: str = "desc",
    limit: int = 60,
    offset: int = 0,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    raw = get_raw(analysis_id, db_path) or {"threads": []}
    events: List[Dict[str, Any]] = []
    for thread in raw.get("threads", []):
        kind_value = thread.get("kind") or "issue"
        events.append(
            {
                "id": "thread-%s" % thread.get("number"),
                "type": "opened",
                "kind": kind_value,
                "date": thread.get("created_at") or "",
                "author": (thread.get("author") or {}).get("login") or "not found",
                "title": ("Opened pull request #%s" if kind_value == "pull_request" else "Opened issue #%s")
                % thread.get("number"),
                "thread_number": thread.get("number"),
                "thread_title": thread.get("title") or "",
                "snippet": " ".join((thread.get("body") or "").split())[:220],
                "url": thread.get("html_url") or "",
            }
        )
        for comment in thread.get("comments") or []:
            events.append(
                {
                    "id": "comment-%s" % comment.get("id"),
                    "type": "comment",
                    "kind": kind_value,
                    "date": comment.get("created_at") or "",
                    "author": comment.get("author") or "not found",
                    "title": "Commented on #%s" % thread.get("number"),
                    "thread_number": thread.get("number"),
                    "thread_title": thread.get("title") or "",
                    "snippet": " ".join((comment.get("body") or "").split())[:240],
                    "url": comment.get("html_url") or "",
                }
            )
    if kind in ("issue", "pull_request"):
        events = [event for event in events if event["kind"] == kind]
    words = [word.lower() for word in query.split() if word.strip()]
    if words:
        def matches(event: Dict[str, Any]) -> bool:
            haystack = " ".join(
                [event["author"], event["title"], event["thread_title"], event["snippet"], str(event["thread_number"]), event["date"]]
            ).lower()
            return all(word in haystack for word in words)

        events = [event for event in events if matches(event)]
    events.sort(key=lambda event: event["date"] or "", reverse=(order != "asc"))
    total = len(events)
    return {"events": events[offset:offset + limit], "total": total, "limit": limit, "offset": offset}


def verify_seal(analysis_id: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    connection = connect(db_path)
    try:
        row = connection.execute(
            "SELECT seal_payload, blind_sha256, blind_sealed_at, model, prompt_version, run_seed FROM analyses WHERE id=?",
            (analysis_id,),
        ).fetchone()
    finally:
        connection.close()
    if not row or not row["seal_payload"]:
        return None
    computed = hashlib.sha256(row["seal_payload"].encode("utf-8")).hexdigest()
    payload = _loads(row["seal_payload"], {})
    return {
        "valid": computed == row["blind_sha256"],
        "algorithm": "SHA-256",
        "expected": row["blind_sha256"],
        "computed": computed,
        "sealed_at": row["blind_sealed_at"],
        "model": row["model"],
        "prompt_version": row["prompt_version"],
        "run_seed": row["run_seed"],
        "input_sha256": payload.get("input_sha256"),
        "decision_count": len(payload.get("decisions") or []),
        "blind": True,
    }
