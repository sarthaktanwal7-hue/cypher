"""Evidence integrity checks for stored Cypher decisions.

Run with:
    .venv/bin/python -m unittest discover -s tests -v

Fails loudly if a stored decision has placeholder reasoning text, an invalid
GitHub evidence URL, an evidence URL that does not resolve, or a quote that is
not in the stored source.
"""

import json
import os
import re
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import cypher_db as db  # noqa: E402
from app.evidence_guard import decision_problems  # noqa: E402
from app.extractor import find_quote  # noqa: E402
from scripts.audit_evidence import check_decision_online  # noqa: E402


def _stored_decisions():
    decisions = []
    db_path, seed_path = db.paths()
    if db_path.exists():
        connection = db.connect(db_path)
        try:
            rows = connection.execute(
                "SELECT analysis_id, id, title, reason, status, alternatives_json, quote, source_url FROM decisions"
            ).fetchall()
        finally:
            connection.close()
        for row in rows:
            decisions.append(
                {
                    "analysis_id": row["analysis_id"],
                    "id": row["id"],
                    "title": row["title"],
                    "reason": row["reason"],
                    "status": row["status"],
                    "alternatives": json.loads(row["alternatives_json"] or "[]"),
                    "quote": row["quote"],
                    "source_url": row["source_url"],
                }
            )
    elif seed_path.exists():
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        for index, item in enumerate(seed.get("decisions") or [], start=1):
            entry = dict(item)
            entry["analysis_id"] = seed.get("id") or "seed"
            entry["id"] = index
            decisions.append(entry)
    return decisions


class EvidenceIntegrityTest(unittest.TestCase):
    def test_no_placeholder_reasoning_or_bad_url_format(self):
        decisions = _stored_decisions()
        self.assertTrue(decisions, "no stored decisions found to check")
        failures = []
        for decision in decisions:
            for problem in decision_problems(decision):
                failures.append(
                    "%s/%s [%s]: %s"
                    % (decision["analysis_id"], decision["id"], decision["title"], problem)
                )
        self.assertEqual(failures, [], "Stored decision evidence is invalid:\n" + "\n".join(failures))

    def test_seed_file_has_no_placeholder_text(self):
        seed_path = ROOT / "data" / "cypher_seed.json"
        if not seed_path.exists():
            self.skipTest("bundled seed file is not present")
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        failures = []
        for item in seed.get("decisions") or []:
            for problem in decision_problems(item):
                failures.append("%s: %s" % (item.get("title"), problem))
        self.assertEqual(failures, [], "Bundled seed has invalid evidence:\n" + "\n".join(failures))

    def test_evidence_urls_resolve_and_quotes_match_stored_source(self):
        if os.environ.get("CYPHER_SKIP_NETWORK_TESTS") == "1":
            self.skipTest("CYPHER_SKIP_NETWORK_TESTS=1")
        decisions = _stored_decisions()
        failures = []
        cache = {}
        for decision in decisions:
            for flag in check_decision_online(decision, cache):
                failures.append("%s/%s: %s" % (decision["analysis_id"], decision["id"], flag))
        # Verify quotes against the saved raw source text too.
        for decision in decisions:
            raw = db.get_raw(decision["analysis_id"]) or {"threads": []}
            sources = []
            for thread in raw.get("threads") or []:
                sources.append(thread.get("body") or "")
                sources.extend(comment.get("body") or "" for comment in thread.get("comments") or [])
            quote = decision.get("quote") or ""
            if not any(find_quote(source, quote) for source in sources):
                failures.append("%s/%s: quote is not in the saved raw source" % (
                    decision["analysis_id"], decision["id"]))
        self.assertEqual(failures, [], "Evidence link audit failed:\n" + "\n".join(failures))


if __name__ == "__main__":
    unittest.main()
