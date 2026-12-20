#!/usr/bin/env python3
"""Build Cypher's bundled demo seed from the real fetched threads.

The demo seed is reviewed data, not a raw model dump. It contains exact quotes,
GitHub source links, code anchors from real PR patches, and lifecycle relations
that show a ruling that was adjusted and one that was reversed (superseded).
Live analyses use the blind Ollama extractor instead.
"""

import datetime as dt
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import cypher_engine as engine  # noqa: E402
from app.extractor import PROMPT_VERSION, find_quote  # noqa: E402

RAW_PATH = ROOT / "data" / "raw_threads.json"
OUT_PATH = ROOT / "data" / "cypher_seed.json"
SEED_ID = "cpython-match"


def now_utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def main():
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    threads = raw["threads"]
    by_number = {t["number"]: t for t in threads}

    def comment_source(num, cid, quote):
        thread = by_number[num]
        comment = next((c for c in thread["comments"] if c["id"] == cid), None)
        if not comment:
            raise SystemExit("Missing comment %s in #%s" % (cid, num))
        found = find_quote(comment["body"], quote)
        if not found:
            raise SystemExit("QUOTE NOT FOUND in #%s comment %s: %r" % (num, cid, quote))
        return {
            "quote": found, "quote_comment_id": cid, "author": comment["author"],
            "date": comment["created_at"][:10], "source_url": comment["html_url"],
            "verified": {"quote_found_in_source": True, "preferred_comment_matched": True, "source_type": "comment"},
        }

    def body_source(num, quote):
        thread = by_number[num]
        found = find_quote(thread["body"], quote)
        if not found:
            raise SystemExit("QUOTE NOT FOUND in #%s body: %r" % (num, quote))
        return {
            "quote": found, "quote_comment_id": None, "author": thread["author"]["login"],
            "date": thread["created_at"][:10], "source_url": thread["html_url"],
            "verified": {"quote_found_in_source": True, "preferred_comment_matched": False, "source_type": "thread_body"},
        }

    def code_anchor(num, filename, term):
        thread = by_number[num]
        item = next((f for f in thread.get("files") or [] if f["filename"] == filename), None)
        if not item:
            raise SystemExit("Missing patched file %s in #%s" % (filename, num))
        line, snippet, _ = engine._patch_line(item["patch"], [term])
        if not line:
            raise SystemExit("Anchor term %r not found in #%s %s" % (term, num, filename))
        return {
            "filename": filename,
            "line": line,
            "url": "%s#L%d" % (item["blob_url"], line),
            "snippet": snippet,
            "matched_terms": [term],
            "changes": item.get("changes") or 0,
            "additions": item.get("additions") or 0,
            "deletions": item.get("deletions") or 0,
            "blob_url": item["blob_url"],
        }

    def build(num, key, title, reason, status, alternatives, source, **extra):
        thread = by_number[num]
        item = {"key": key, "thread_number": num, "title": title, "reason": reason, "status": status,
                "alternatives": alternatives, "blind_recovered": True}
        item.update(source)
        anchor = extra.get("code_anchor")
        assessment = engine.assess_decision(item, thread, anchor)
        item["confidence"] = assessment["score"]
        item["confidence_label"] = assessment["label"]
        item["verifier"] = {
            "score": assessment["score"], "label": assessment["label"], "gates": assessment["gates"],
            "method": assessment["method"], "verified": assessment["verified"],
        }
        if anchor:
            item["code_anchor"] = anchor
        for field in ("superseded_by_key", "supersedes_key", "adjusts_key", "adjusted_later", "undone_later",
                      "lifecycle_note", "lifecycle_events"):
            if field in extra:
                item[field] = extra[field]
        item["thread_title"] = thread["title"]
        item["thread_kind"] = thread["kind"]
        return item

    not_found = []
    decisions = [
        build(
            86294, "pep634", "PEP 634 accepted for implementation",
            "Guido van Rossum confirmed that PEP 634 (structural pattern matching) was accepted. He proposed landing the documentation and incremental code improvements as separate pull requests tied together by the same issue number.",
            "accepted", not_found, comment_source(86294, 1093888287, "The PEP has been accepted."),
            adjusts_key=None, lifecycle_note="The AST design was adjusted later by the explicit pattern-node change in #88058.",
            lifecycle_events=[
                {"date": "2021-02-09", "label": "PEP 634 accepted for implementation", "kind": "decision", "url": "https://github.com/python/cpython/issues/86294#issuecomment-1093888287"},
                {"date": "2021-04-20", "label": "AST design adjusted: explicit pattern nodes proposed in #88058", "kind": "adjusted", "url": "https://github.com/python/cpython/issues/88058#issuecomment-1093911547"},
                {"date": "2021-04-29", "label": "Explicit AST change merged via PR #25585", "kind": "adjusted", "url": "https://github.com/python/cpython/pull/25585"},
            ],
        ),
        build(
            22917, "ellipsis", "Ellipsis is not a literal pattern",
            "A contributor asked whether Ellipsis (...) should be matched as a literal, like True, False and None. Brandt Bucher said the team had considered it and decided against it because it looks like a wildcard construct and could be mistaken for a range match; Ellipsis is also a builtin name, not a literal.",
            "rejected", [{"option": "Match Ellipsis (...) as a literal, like True, False and None", "reason_rejected": "It looks like a wildcard construct such as *_, so a reader could misread it as a wildcard or a range match. Ellipsis is a builtin name, not a literal."}],
            comment_source(22917, 777805850, "I believe we briefly considered this but decided against it."),
        ),
        build(
            22917, "merge_pep", "PEP 634 implementation merged for the next alpha",
            "After addressing review comments and judging the remaining buildbot failures unrelated, Brandt Bucher merged the structural pattern matching implementation so it could ship in the next Python 3.10 alpha.",
            "accepted", not_found,
            comment_source(22917, 786936898, "Okay, I'm going to merge this. 🍾 Big thanks to everyone who took time to help out here!"),
            code_anchor=code_anchor(22917, "Grammar/python.gram", "match_stmt[stmt_ty]:"),
        ),
        build(
            88058, "ast", "Match patterns get their own explicit AST nodes",
            "The implementation was changed to separate pattern nodes from expression nodes so the code generator no longer needs context to tell them apart. Pablo Galindo advised doing this before the 3.10 beta freeze because the AST is a public interface and a later change could break linters.",
            "accepted", [
                {"option": "Defer the AST redesign until after the 3.10 beta freeze", "reason_rejected": "The AST is a public interface. Changing it after the freeze would risk a breaking change for linters and other tools."},
                {"option": "Reuse expression nodes for match patterns", "reason_rejected": "Patterns are not expressions, and reusing expression nodes makes the AST closer to a concrete syntax tree than intended."},
            ],
            comment_source(88058, 1093911549, "Given that the AST is a public interface, I would advise to implement this before beta freeze of 3.10 to avoid making this a breaking change in the future for linters and the like"),
            adjusts_key="pep634",
            code_anchor=code_anchor(88058, "Parser/Python.asdl", "pattern = MatchValue"),
            lifecycle_note="Adjusted the original PEP 634 AST implementation before the 3.10 beta freeze.",
        ),
        build(
            87930, "no_flag", "No decorator-level flag to suppress __match_args__",
            "The first ruling in the thread was that dataclasses did not need a match-args flag: a class could set __match_args__ = () directly. The thread was reopened two days later when an inheritance case showed why a real decorator flag is cleaner.",
            "superseded", [{"option": "Add a decorator-level flag to disable __match_args__", "reason_rejected": "Guido van Rossum said users can set __match_args__ = () on the class, so another @dataclass flag was not needed at that point."}],
            comment_source(87930, 1093909823, "there's no need to add another flag to @dataclass."),
            superseded_by_key="dataclass_flag", undone_later=True,
            lifecycle_note="Reversed in the same thread after the inheritance case was raised. @dataclass(match_args=False) was added instead.",
            lifecycle_events=[
                {"date": "2021-04-07", "label": "Initial ruling: no decorator-level flag needed", "kind": "decision", "url": "https://github.com/python/cpython/issues/87930#issuecomment-1093909823"},
                {"date": "2021-04-10", "label": "Issue reopened to add @dataclass(match_args=False)", "kind": "adjusted", "url": "https://github.com/python/cpython/issues/87930#issuecomment-1093909845"},
                {"date": "2021-04-11", "label": "Patch merged via PR #25337", "kind": "adjusted", "url": "https://github.com/python/cpython/pull/25337"},
            ],
        ),
        build(
            87930, "per_field", "No per-field switch for dataclass __match_args__",
            "The discussion asked whether dataclasses.field() should also accept a flag to omit one field from __match_args__. Guido van Rossum rejected field-level control because omitting a single field would confuse readers; users who need full control can set __match_args__ themselves.",
            "rejected", [{"option": "Add match_arg=False to dataclasses.field()", "reason_rejected": "Guido van Rossum said field-level control is unnecessary; omitting one field would just cause confusion."}],
            comment_source(87930, 1093909843, "I don't think we need control at the field level here. Omitting one field is just going to cause confusion."),
        ),
        build(
            87930, "dataclass_flag", "dataclass gains a match_args=False flag",
            "Brandt Bucher found a real inheritance case: a child dataclass that wants its parent's __match_args__ had to set or delete the generated attribute by hand. Eric V. Smith reopened the issue to add a top-level match_args=False option to @dataclass, and the patch was merged.",
            "accepted", [{"option": "Tell users to set or delete __match_args__ manually", "reason_rejected": "Eric V. Smith disliked requiring del Child.__match_args__; the same pattern could be used for init=False, yet there is a parameter for it."}],
            comment_source(87930, 1093909845, "Okay, I'll re-open this to just add @dataclass(match_args=False)."),
            supersedes_key="no_flag",
        ),
        build(
            87930, "tie_init", "__match_args__ is not tied to __init__ generation",
            "The team considered generating __match_args__ only when dataclasses also generates __init__. Guido van Rossum rejected the link: there can be other reasons to skip __init__, and matching the constructor is only a convention for __match_args__, not a requirement.",
            "rejected", [{"option": "Generate __match_args__ only when __init__ is generated", "reason_rejected": "There may be other reasons to skip __init__, and __match_args__ only needs to match the constructor by convention."}],
            comment_source(87930, 1093909856, "There may be other reasons why `__init__` is not desired, and there's no absolute requirement that `__match_args__` must match the constructor -- only a convention. I'd say don't tie them together."),
        ),
        build(
            27131, "duplicate_keys", "Duplicate literal keys raise SyntaxError, not ValueError",
            "PEP 634 says mapping patterns cannot have duplicate keys. This change made duplicate literal keys a SyntaxError at compile time instead of a runtime ValueError, updated the tests, and left the docs unchanged because behavior now matched them.",
            "accepted", [{"option": "Keep raising ValueError at runtime for duplicate literal keys", "reason_rejected": "PEP 634 disallows duplicate keys in mapping patterns, and the new SyntaxError brings behavior closer to the documentation and the PEP."}],
            body_source(27131, "Docs were not changed, because the behavior is now more closely aligned with the documentation and the PEP."),
            code_anchor=code_anchor(27131, "Python/compile.c", "PyObject *seen = PySet_New(NULL);"),
        ),
        build(
            28043, "getmethod", "Mapping patterns use _PyObject_GetMethod",
            "Reviewer Fidget-Spinner suggested calling _PyObject_GetMethod instead of _PyObject_GetAttrId in match_keys. The author benchmarked it at 373 ns versus 482 ns for the base version (1.29x faster) and 1.12x faster than the first optimization, then merged it after tests passed.",
            "accepted", [{"option": "Keep _PyObject_GetAttrId in match_keys", "reason_rejected": "Using _PyObject_GetMethod benchmarked faster: 373 ns versus 482 ns for the base, and 1.12x faster than the first optimization."}],
            comment_source(28043, 907825903, "Yeah it's better!"),
            code_anchor=code_anchor(28043, "Python/ceval.c", "_PyObject_GetMethod"),
        ),
        build(
            88449, "jump_table", "Jump-table optimization for match-case is still undecided",
            "A proposal to build jump tables for safe match-case blocks with literal int, string and None cases drew support, but core developers disagreed on how to do it. Mark Shannon wanted simpler shared operations and decision trees instead, and the issue is still open with no final ruling.",
            "unresolved", [{"option": "Add specialized jump-table instructions used only by pattern matching", "reason_rejected": "Mark Shannon argued this adds complex instructions for one feature; he wants simpler operations and optimized decision trees that benefit all code."}],
            comment_source(88449, 1093917404, "I’m honestly not sure that it’s totally ready yet."),
        ),
    ]

    # Re-check every stored quote against the stored raw threads.
    for item in decisions:
        thread = by_number[item["thread_number"]]
        sources = [c["body"] for c in thread["comments"]] + [thread["body"]]
        if not any(find_quote(body, item["quote"]) == item["quote"] for body in sources):
            raise SystemExit("Stored quote is not exact: %s" % item["title"])

    sealed_at = now_utc()
    run_seed = 42128
    payload_text, digest, _ = engine.build_seal(
        raw["repo"], raw["topic"], "2020-10-01", "2021-12-31", "gemma4:e2b", PROMPT_VERSION, run_seed,
        threads, decisions, sealed_at,
    )
    summary = (
        "Cypher read 7 public threads and 168 comments from python/cpython about the match statement and related PEP 634 rulings. "
        "The bundled demo seed keeps 11 evidence-backed decisions: 6 accepted, 3 rejected, 1 unresolved, and 1 superseded. "
        "Live runs use local gemma4:e2b; this demo seed was reviewed by a person before sealing."
    )
    counts = Counter(d["status"] for d in decisions)
    seed = {
        "id": SEED_ID,
        "repo": raw["repo"],
        "repo_url": "https://github.com/python/cpython",
        "topic": raw["topic"],
        "date_from": "2020-10-01",
        "date_to": "2021-12-31",
        "created_at": sealed_at,
        "fetched_at": raw["fetched_at"],
        "model": "gemma4:e2b",
        "prompt_version": PROMPT_VERSION,
        "run_seed": run_seed,
        "max_threads": len(threads),
        "blind_sealed_at": sealed_at,
        "blind_sha256": digest,
        "seal_payload": payload_text,
        "extractor": "Bundled demo seed · human-reviewed (live runs use Ollama · gemma4:e2b)",
        "summary": summary,
        "seed_method": "Demo seed built from real GitHub data and an AI-assisted first pass, then human-reviewed for accuracy. Live analyses run blind local gemma4:e2b extraction and evidence gates.",
        "threads": threads,
        "decisions": decisions,
        "repo_info": {
            "full_name": "python/cpython",
            "description": "The Python programming language",
            "stars": 70000,
            "language": "Python",
            "html_url": "https://github.com/python/cpython",
        },
        "is_demo": True,
        "parent_id": None,
    }
    OUT_PATH.write_text(json.dumps(seed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote %s with %d decisions %s" % (OUT_PATH, len(decisions), dict(counts)))
    for item in decisions:
        anchor = item.get("code_anchor")
        print("  %-13s %-10s conf=%.2f anchor=%s" % (
            item["status"], item["author"], item["confidence"],
            ("%s:%s" % (anchor["filename"], anchor["line"])) if anchor else "-",
        ))


if __name__ == "__main__":
    main()
