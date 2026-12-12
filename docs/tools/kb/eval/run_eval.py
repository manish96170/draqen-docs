#!/usr/bin/env python3
"""KB eval runner: asks every question in questions.yaml through the same code path as the MCP tools and scores the answers.

Offline and deterministic. Metrics: hit@1/3/5 and MRR over positive kb_search questions, status correctness, negative
correctness. Exit code 0 passes, 1 when a threshold is missed, 2 when the question file is malformed or the index is missing.
Format of the question file: see README.md in this directory.
"""
import argparse
import fnmatch
import io
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(KB, "index"))
sys.path.insert(0, os.path.join(KB, "mcp"))
import build  # noqa: E402
import kb_truth as T  # noqa: E402
import search as S  # noqa: E402
import tools  # noqa: E402

DEFAULT_QUESTIONS = os.path.join(HERE, "questions.yaml")
THRESHOLDS = {"hit3": 0.80, "status": 0.90, "negative": 1.0}
TOOLS = ("kb_search", "kb_status")
KEYS = ("id", "question", "tool", "args", "expect", "status", "negative", "api", "absent", "file_wide", "why")
STATUS_WORDS = ("built", "designed", "proposed", "mixed", "contract", "unconfirmed", "in_progress", "not_confirmed", "undecidable",
                "unknown", "partly_built")
SEARCH_LIMIT = 5
MAX_BARE_FILE_CHUNKS = 8
IGNORED_SUBJECT = frozenset(("draqen", "have", "there", "exist", "exists", "built", "build"))
ID_RX = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")


class QuestionError(Exception):
    pass


def parse_questions(text):
    """Strict line-based subset of YAML: a list of flat mappings. Returns a list of dicts or raises QuestionError."""
    items, cur, errs = [], None, []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw:
            errs.append("line %d: tabs are not allowed" % n)
            continue
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("- "):
            cur = {"_line": n}
            items.append(cur)
            body = line[2:]
        elif line.startswith("  ") and cur is not None:
            body = line[2:]
        else:
            errs.append("line %d: expected '- key: value' or '  key: value'" % n)
            continue
        key, sep, val = body.partition(":")
        key, val = key.strip(), val.strip()
        if not sep or key not in KEYS:
            errs.append("line %d: unknown or malformed key %r (allowed: %s)" % (n, key, ", ".join(KEYS)))
            continue
        if key in cur:
            errs.append("line %d: duplicate key %r" % (n, key))
            continue
        if not val:
            errs.append("line %d: empty value for %r" % (n, key))
            continue
        if key != "args" and (": " in val or " #" in val):
            errs.append("line %d: value of %r must not contain ': ' or ' #' (keeps the file valid YAML)" % (n, key))
            continue
        cur[key] = val
    out, seen = [], set()
    for it in items:
        ln = it.pop("_line")
        errs += ["question at line %d: %s" % (ln, m) for m in _check(it, seen)]
        out.append(it)
    if not out and not errs:
        errs.append("no questions found")
    if errs:
        raise QuestionError("\n".join(errs))
    return out


def _check(q, seen):
    errs = []
    for k in ("id", "question", "tool"):
        if k not in q:
            errs.append("missing %r" % k)
    if errs:
        return errs
    if not ID_RX.fullmatch(q["id"]):
        errs.append("bad id %r" % q["id"])
    if q["id"] in seen:
        errs.append("duplicate id %r" % q["id"])
    seen.add(q["id"])
    if q["tool"] not in TOOLS:
        errs.append("tool must be one of %s" % ", ".join(TOOLS))
    for k in ("negative", "api", "file_wide"):
        if k in q:
            if q[k] not in ("true", "false"):
                errs.append("%r must be true or false" % k)
            q[k] = q[k] == "true"
        else:
            q[k] = False
    if "args" in q:
        try:
            a = json.loads(q["args"])
            if not isinstance(a, dict):
                raise ValueError
            q["args"] = a
        except ValueError:
            errs.append("args must be a JSON object")
    elif q["tool"] == "kb_status":
        errs.append("kb_status needs args such as {\"ref\": \"F00-U43\"}")
    else:
        q["args"] = {"query": q["question"]}
    if "status" in q and q["status"] not in STATUS_WORDS:
        errs.append("status must be one of %s" % ", ".join(STATUS_WORDS))
    q["absent"] = [p.strip().lower() for p in q["absent"].split("|") if p.strip()] if "absent" in q else []
    q["expect"] = [p.strip() for p in q["expect"].split("|") if p.strip()] if "expect" in q else []
    if q["file_wide"] and not q.get("why"):
        errs.append("file_wide: true needs a why: explanation")
    if q["absent"] and not q["negative"]:
        errs.append("absent is only for negative questions")
    if q["negative"]:
        if q["expect"]:
            errs.append("a negative question has no expected sources")
    elif q["tool"] == "kb_search" and not q["expect"]:
        errs.append("a positive kb_search question needs expect")
    elif q["tool"] == "kb_status" and "status" not in q:
        errs.append("a positive kb_status question needs status")
    return errs


def matches(res, pat):
    """pat is a file path, 'file#section' (substring of the section path, case-insensitive) or a glob on the file."""
    sect = None
    if "#" in pat:
        pat, sect = pat.split("#", 1)
    f = res.get("source_file") or ""
    if not (f == pat or ("*" in pat and fnmatch.fnmatchcase(f, pat))):
        return False
    return sect is None or sect.lower() in (res.get("section_path") or "").lower()


def _truth_ok(status, text):
    return status == "built" or T.CANNOT_CONFIRM in text or T.NOT_BUILT in text


def run_question(db, q):
    text, st = tools.call(db, q["tool"], q["args"])
    r = {"id": q["id"], "question": q["question"], "tool": q["tool"], "negative": q["negative"]}
    if q["tool"] == "kb_status":
        status = st["status"] if st.get("found") else "unknown"
        r["got_status"] = status
        if q["negative"]:
            r["ok"] = (not st.get("found") or status in ("not_confirmed", "unknown")) and T.CANNOT_CONFIRM in text
        else:
            r["expected_status"] = q["status"]
            r["ok"] = status == q["status"] and _truth_ok(status, text)
            r["status_ok"] = r["ok"]
        r["top"] = [] if not st.get("found") else [{"source_file": st.get("source_file"), "section_path": st.get("section_path"),
                                                    "status": status}]
        return r
    res = st.get("results", [])
    r["top"] = [{"source_file": x["source_file"], "section_path": x["section_path"], "status": x["status"]} for x in res[:3]]
    if q["negative"]:
        top = res[:3]
        if q["absent"]:
            claims = [x for x in top if any(t in " ".join((x["title"], x["section_path"], x["snippet"])).lower() for t in q["absent"])]
        else:
            claims = [x for x in top if x["status"] == "built"]
        verdict = (not res) or bool(st.get("no_match_terms"))
        subject = [t for t in S.distinctive_terms(q["args"].get("query", "")) if t not in IGNORED_SUBJECT]
        built = [x for x in top if x["status"] == "built" and not all(S.term_in(t, x["snippet"].lower()) for t in subject)]
        r["ok"] = verdict and not built and not claims and (not res or T.CANNOT_CONFIRM in text)
        return r
    rank = next((i + 1 for i, x in enumerate(res) if any(matches(x, p) for p in q["expect"])), None)
    r["rank"] = rank
    r["ok"] = rank is not None and rank <= 3
    if "status" in q:
        r["expected_status"] = q["status"]
        hit = res[rank - 1] if rank else None
        r["got_status"] = hit["status"] if hit else None
        r["status_ok"] = bool(hit) and hit["status"] == q["status"] and _truth_ok(hit["status"], text)
    return r


def _rate(n, d):
    return round(n / d, 4) if d else None


def check_expectations(db, questions):
    """Reject a bare-file expectation for a file with more than MAX_BARE_FILE_CHUNKS chunks unless the question is file_wide."""
    errs = []
    for q in questions:
        if q["negative"] or q["file_wide"]:
            continue
        for p in q["expect"]:
            if "#" in p or "*" in p:
                continue
            n = db.execute("SELECT COUNT(*) FROM chunks WHERE source_file = ?", (p,)).fetchone()[0]
            if n > MAX_BARE_FILE_CHUNKS:
                errs.append("%s: bare file %s has %d chunks (more than %d); use file#section or set file_wide: true with why:"
                            % (q["id"], p, n, MAX_BARE_FILE_CHUNKS))
    if errs:
        raise QuestionError("\n".join(errs))


def evaluate(db, questions, thresholds=None):
    check_expectations(db, questions)
    th = dict(THRESHOLDS, **(thresholds or {}))
    api = (db.execute("SELECT value FROM meta WHERE key='api_included'").fetchone() or ["no"])[0] == "yes"
    run, skipped = [], []
    for q in questions:
        if q["api"] and not api:
            skipped.append(q["id"])
        else:
            run.append(run_question(db, q))
    pos = [r for r in run if r["tool"] == "kb_search" and not r["negative"]]
    neg = [r for r in run if r["negative"]]
    stat = [r for r in run if "status_ok" in r]
    m = {"questions": len(questions), "evaluated": len(run), "skipped_api": skipped, "positive_search": len(pos),
         "negatives": len(neg), "status_questions": len(stat), "api_included": api}
    for k in (1, 3, 5):
        m["hit@%d" % k] = _rate(sum(1 for r in pos if r["rank"] and r["rank"] <= k), len(pos))
    m["mrr"] = round(sum(1.0 / r["rank"] for r in pos if r["rank"]) / len(pos), 4) if pos else None
    m["status_correctness"] = _rate(sum(1 for r in stat if r["status_ok"]), len(stat))
    m["negative_correctness"] = _rate(sum(1 for r in neg if r["ok"]), len(neg))
    fails = []
    for key, name, want in (("hit@3", "hit@3", th["hit3"]), ("status_correctness", "status correctness", th["status"]),
                            ("negative_correctness", "negative correctness", th["negative"])):
        if m[key] is None or m[key] < want:
            fails.append("%s %s is below %s" % (name, m[key], want))
    failing = [r for r in run if not r["ok"] or r.get("status_ok") is False]
    return {"metrics": m, "thresholds": th, "failures": fails, "failing_questions": failing, "passed": not fails}


def report_text(rep):
    m = rep["metrics"]
    L = ["KB eval: %d questions, %d evaluated (api contract %s)" % (m["questions"], m["evaluated"],
                                                                  "included" if m["api_included"] else "not in this index"),
         "positive search questions: %d | status questions: %d | negative questions: %d" % (
             m["positive_search"], m["status_questions"], m["negatives"]),
         "hit@1 %s  hit@3 %s  hit@5 %s  MRR %s" % (m["hit@1"], m["hit@3"], m["hit@5"], m["mrr"]),
         "status correctness %s  negative correctness %s" % (m["status_correctness"], m["negative_correctness"])]
    if m["skipped_api"]:
        L.append("skipped (need the api contract): %s" % ", ".join(m["skipped_api"]))
    for r in rep["failing_questions"]:
        L.append("FAIL %s: %s" % (r["id"], r["question"]))
        if "expected_status" in r:
            L.append("  expected status %s, got %s" % (r["expected_status"], r.get("got_status")))
        for i, t in enumerate(r["top"], 1):
            L.append("  %d. %s | %s | %s" % (i, t["source_file"], (t["section_path"] or "")[-60:], t["status"]))
    L.append("thresholds: hit@3 >= %s, status >= %s, negatives >= %s" % (
        rep["thresholds"]["hit3"], rep["thresholds"]["status"], rep["thresholds"]["negative"]))
    L.append("RESULT: PASS" if rep["passed"] else "RESULT: FAIL (%s)" % "; ".join(rep["failures"]))
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--questions", default=DEFAULT_QUESTIONS)
    ap.add_argument("--db", help="use this index instead of building one")
    ap.add_argument("--docs-root", default=os.path.abspath(os.path.join(KB, "..", "..", "..")))
    ap.add_argument("--api-root", help="draqen-api checkout, adds the contract questions")
    ap.add_argument("--api-ref", help="git ref of the api repo to read (for example origin/main)")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--report-file", help="also write the JSON report here")
    ap.add_argument("--min-hit3", type=float, default=THRESHOLDS["hit3"])
    ap.add_argument("--min-status", type=float, default=THRESHOLDS["status"])
    ap.add_argument("--min-negative", type=float, default=THRESHOLDS["negative"])
    a = ap.parse_args(argv)
    try:
        with open(a.questions, encoding="utf-8") as f:
            questions = parse_questions(f.read())
    except (OSError, QuestionError) as e:
        print("question file problem:\n%s" % e, file=sys.stderr)
        return 2
    tmp = None
    db_path = a.db
    if not db_path:
        tmp = tempfile.mkdtemp()
        db_path = os.path.join(tmp, "kb-eval.sqlite")
        build.build(a.docs_root, db_path, api_root=a.api_root, api_ref=a.api_ref, log=io.StringIO())
    if not os.path.exists(db_path):
        print("index not found: %s" % db_path, file=sys.stderr)
        return 2
    try:
        db = S.connect(db_path)
        try:
            check_expectations(db, questions)
        except QuestionError as e:
            print("question file problem:\n%s" % e, file=sys.stderr)
            return 2
        rep = evaluate(db, questions, {"hit3": a.min_hit3, "status": a.min_status, "negative": a.min_negative})
        db.close()
    finally:
        if tmp:
            for f in os.listdir(tmp):
                os.remove(os.path.join(tmp, f))
            os.rmdir(tmp)
    blob = json.dumps(rep, indent=2, sort_keys=True)
    if a.report_file:
        with open(a.report_file, "w", encoding="utf-8") as f:
            f.write(blob + "\n")
    print(blob if a.json else report_text(rep))
    return 0 if rep["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
