"""Query helpers over the KB index (read-only). Importable: search, get_chunk, get_doc, status_of, related.

User text never reaches FTS5 as syntax: every token is quoted.
"""
import json
import os
import re
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
STATUS_PATH = os.path.join(HERE, "..", "status.json")
SNIPPET_LEN = 240
# bm25 weights follow the FTS column order: title, section_path, body, keys
BM25_WEIGHTS = (4.0, 3.0, 1.0, 6.0)
_TOKEN = re.compile(r"[^\W_]+(?:[-.:][^\W_]+)*", re.UNICODE)
MAX_TOKENS = 24
FIELDS = ("chunk_id", "doc_id", "title", "section_path", "feature_ids", "status", "declared_status", "status_basis", "audience",
          "entitlement", "source_file", "line_start", "line_end", "repo", "commit_sha", "source_kind", "body")


def connect(path):
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    db.row_factory = sqlite3.Row
    return db


def sanitize(query):
    """Turn arbitrary user text into a safe FTS5 query (quoted tokens joined by OR), or '' when nothing is searchable.

    Hyphenated and dotted ids such as F00-U43 stay one phrase; the unicode61 tokenizer splits them the same way.
    """
    if not isinstance(query, str):
        return ""
    toks = []
    for m in _TOKEN.finditer(query):
        t = m.group(0)
        toks.append(t)
        if len(toks) >= MAX_TOKENS:
            break
    return " OR ".join('"%s"' % t.replace('"', '""') for t in toks)


def _row(r, with_body=True):
    d = {k: r[k] for k in FIELDS if k != "body"}
    d["feature_ids"] = [f for f in d["feature_ids"].split(",") if f]
    d["commit"] = d.pop("commit_sha")
    if with_body:
        d["body"] = r["body"]
    return d


def search(db, query, feature=None, status=None, audience=None, source_kind=None, limit=10, snippet=True):
    """Ranked chunks (best first). Lower raw bm25 is better; 'score' is its negation so higher is better."""
    q = sanitize(query)
    if not q:
        return []
    try:
        limit = max(1, min(int(limit), 100))
    except (TypeError, ValueError):
        limit = 10
    where, args = ["chunks_fts MATCH ?"], [q]
    if feature:
        where.append("(',' || c.feature_ids || ',') LIKE ?")
        args.append("%%,%s,%%" % str(feature).upper().replace("%", ""))
    for col, val in (("status", status), ("audience", audience), ("source_kind", source_kind)):
        if val:
            where.append("c.%s = ?" % col)
            args.append(val)
    sql = ("SELECT c.*, bm25(chunks_fts, %s) AS rank FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
           "WHERE %s ORDER BY rank, c.id LIMIT ?" % (", ".join(str(w) for w in BM25_WEIGHTS), " AND ".join(where)))
    out = []
    for r in db.execute(sql, args + [limit]):
        d = _row(r, with_body=not snippet)
        if snippet:
            d["snippet"] = _snippet(r["body"])
        d["score"] = round(-r["rank"], 6)
        out.append(d)
    return out


def _snippet(body):
    one = " ".join(body.split())
    return one if len(one) <= SNIPPET_LEN else one[:SNIPPET_LEN].rsplit(" ", 1)[0] + " ..."


def get_chunk(db, chunk_id):
    r = db.execute("SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
    return _row(r) if r else None


def get_doc(db, ref):
    """ref is a doc_id, a source file path, or 'file#Section path'. Returns {'doc_id', 'chunks': [...]} or None."""
    sect = None
    if "#" in ref:
        ref, sect = ref.split("#", 1)
    rows = db.execute("SELECT * FROM chunks WHERE doc_id = ? OR source_file = ? ORDER BY source_file, line_start, id",
                      (ref, ref)).fetchall()
    if sect:
        s = sect.strip().lower()
        rows = [r for r in rows if r["section_path"].lower() == s or r["section_path"].lower().endswith("> " + s)]
    if not rows:
        return None
    return {"doc_id": rows[0]["doc_id"], "title": rows[0]["title"], "source_file": rows[0]["source_file"],
            "chunks": [_row(r) for r in rows]}


def load_status(path=STATUS_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def status_of(ref, status=None):
    """Status of a unit id ('F00:U43', 'F00-U43', 'F00-U43' without prefix) or a feature id ('F04').

    Never says built without evidence: unknown and not_confirmed both answer that built cannot be confirmed.
    """
    status = status or load_status()
    ref = (ref or "").strip()
    if re.fullmatch(r"[Ff]\d\d", ref):
        f = status.get("features", {}).get(ref.upper())
        if not f:
            return {"ref": ref, "kind": "feature", "status": "unknown", "evidence": [], "answer": _unconfirmed(ref)}
        ans = ("%s: %d of %d units built, %d not confirmed, %d in progress, %d undecidable (%s)." % (
            ref.upper(), f["built"], f["units"], f["not_confirmed"], f["in_progress"], f["undecidable"], f["status"]))
        if f["built"] != f["units"]:
            ans += " " + _unconfirmed(ref.upper())
        return {"ref": ref.upper(), "kind": "feature", "status": f["status"], "counts": f, "evidence": [], "answer": ans}
    units = status.get("units", {})
    cands = [ref, ref.upper(), ref.upper().replace("-", ":", 1)]
    m = re.match(r"^(F\d\d)[-:](.+)$", ref, re.I)
    if m:
        cands += ["%s:%s" % (m.group(1).upper(), m.group(2).upper()), "%s:%s-%s" % (m.group(1).upper(), m.group(1).upper(), m.group(2).upper())]
    for c in cands:
        if c in units:
            u = units[c]
            ans = "%s: %s (evidence: %s)." % (c, u["status"], ", ".join(u.get("evidence", [])) or "none")
            if u["status"] != "built":
                ans += " " + _unconfirmed(c)
            return {"ref": c, "kind": "unit", "status": u["status"], "evidence": u.get("evidence", []),
                    "feature": u.get("feature"), "answer": ans}
    return {"ref": ref, "kind": "unknown", "status": "unknown", "evidence": [], "answer": _unconfirmed(ref)}


def _unconfirmed(ref):
    return "I cannot confirm %s is built; status.json has no evidence that it is." % ref


def related(db, feature, limit=20):
    """Docs, contract operations and units that mention the feature, plus co-occurring features."""
    feature = str(feature).upper()
    like = "%%,%s,%%" % feature
    docs = [dict(r) for r in db.execute(
        "SELECT doc_id, title, source_file, source_kind, status, COUNT(*) AS chunks FROM chunks "
        "WHERE (',' || feature_ids || ',') LIKE ? AND source_kind IN ('doc','contract') "
        "GROUP BY doc_id, source_file ORDER BY source_kind, source_file, doc_id LIMIT ?", (like, int(limit)))]
    counts = {}
    for r in db.execute("SELECT source_kind, COUNT(*) AS n FROM chunks WHERE (',' || feature_ids || ',') LIKE ? "
                        "GROUP BY source_kind ORDER BY source_kind", (like,)):
        counts[r["source_kind"]] = r["n"]
    others = {}
    for r in db.execute("SELECT feature_ids FROM chunks WHERE (',' || feature_ids || ',') LIKE ?", (like,)):
        for f in r["feature_ids"].split(","):
            if f and f != feature:
                others[f] = others.get(f, 0) + 1
    deps = []
    for r in db.execute("SELECT doc_id, body FROM chunks WHERE source_kind = 'unit' AND feature_ids = ?", (feature,)):
        m = re.search(r"^deps: (.*)$", r["body"], re.M)
        for d in re.findall(r"F\d\d", m.group(1) if m else ""):
            if d != feature:
                others[d] = others.get(d, 0) + 1
                deps.append(d)
    top = sorted(others.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return {"feature": feature, "docs": docs, "chunk_counts": counts, "related_features": [f for f, _ in top],
            "depends_on": sorted(set(deps))}
