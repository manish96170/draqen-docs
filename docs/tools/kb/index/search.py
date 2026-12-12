"""Query helpers over the KB index (read-only). Importable: search, get_chunk, get_doc, status_of, related.

User text never reaches FTS5 as syntax: every token is quoted.
"""
import json
import os
import re
import sqlite3
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
STATUS_PATH = os.path.join(HERE, "..", "status.json")
SNIPPET_LEN = 240
# bm25 weights follow the FTS column order: title, section_path, body, keys
BM25_WEIGHTS = (4.0, 3.0, 1.0, 6.0)
_TOKEN = re.compile(r"[^\W_]+(?:[-.:][^\W_]+)*", re.UNICODE)
MAX_TOKENS = 24
# Words that ask for an API operation. They are meta words, not content: dropped from the match (when other words remain) and
# they lift contract chunks, so "which operation creates a webhook" finds createWebhook before prose that mentions it.
CONTRACT_HINTS = frozenset(("operation", "operations", "endpoint", "endpoints", "operationid", "route", "routes"))
CONTRACT_BONUS = 4.0
# Several chunks of one section (long sections are split) count as one result; fetch extra rows so the list is still full.
OVERFETCH = 4
# Re-ranking of the BM25 candidate pool (generic retrieval principles, see the index README):
PHRASE_ON = True   # adjacent query words also match as a phrase (bigram bonus)
POOL = 80            # candidates taken from BM25 before re-ranking
PRIOR_W = 0.5        # bm25 score is scaled down by this fraction for logs, proposals and generated reference (still findable)
LOW_PRIOR = ("docs/build/lanes/", "docs/build/claims/", "docs/build/WAVE1-", "docs/review/", "docs/research/", "docs/spikes/",
             "docs/diagrams/", "docs/db/tables/", "docs/PLAN-FOR-REVIEW", "docs/review-findings", "docs/REVIEW-PACK",
             "docs/SANITISE-REPORT")
# Question words carry no signal in an OR query and drown the content words; dropped only when something else remains.
STOPWORDS = frozenset("a an and are as at be been by can could did do does for from has have how i if in is it its of on or "
                      "should so than that the their there these this to us was we were what when where which who whom whose why "
                      "will with would you your "
                      "built exist exists implemented available shipped done have has".split())
FIELDS = ("chunk_id", "doc_id", "title", "section_path", "feature_ids", "status", "declared_status", "status_basis", "audience",
          "entitlement", "source_file", "line_start", "line_end", "repo", "commit_sha", "source_kind", "body")


def connect(path):
    """Open the index read-only (URI mode=ro plus PRAGMA query_only), so no statement can write."""
    db = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)), uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    return db


def contract_intent(query):
    return isinstance(query, str) and any(t.lower() in CONTRACT_HINTS for t in (m.group(0) for m in _TOKEN.finditer(query)))


def distinctive_terms(query):
    """Lower-cased content words of a query (no question words, no operation words), in order, without duplicates."""
    if not isinstance(query, str):
        return []
    toks = [m.group(0).lower() for m in _TOKEN.finditer(query)][:MAX_TOKENS]
    out = [t for t in toks if t not in STOPWORDS and t not in CONTRACT_HINTS]
    return list(dict.fromkeys(out))


def term_in(term, text):
    """True when text (lower case) contains the term or a word sharing its stem (first 5 characters)."""
    stem = term[:5] if len(term) > 5 else term
    return stem in text


PROXIMITY = 6
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
CORPUS_NAMES = frozenset(("draqen",))


def _near(terms, text):
    """True when every term (by stem) occurs within PROXIMITY consecutive words of the text."""
    words = _WORD.findall(text)
    pos = {t: [i for i, w in enumerate(words) if term_in(t, w)] for t in terms}
    if any(not v for v in pos.values()):
        return False
    first = min(terms, key=lambda t: len(pos[t]))
    for i in pos[first]:
        if all(any(abs(j - i) <= PROXIMITY for j in pos[t]) for t in terms):
            return True
    return False


def missing_terms(query, texts):
    """Distinctive query terms (the product name excluded) not found together: [] when some text has all of them within
    PROXIMITY words, else the terms no text has at all, else all of them (they occur only apart from each other)."""
    terms = [t for t in distinctive_terms(query) if t not in CORPUS_NAMES]
    if not terms:
        return []
    low = [t.lower() for t in texts]
    if any(_near(terms, x) for x in low):
        return []
    return [t for t in terms if not any(term_in(t, x) for x in low)] or terms


def _phrase_ok(a, b, terms):
    """Adjacent pair worth matching as a phrase: at least one content word, no stopword-only pairs, no operation words."""
    return (a.lower() not in STOPWORDS or b.lower() not in STOPWORDS) and (a in terms or b in terms) and not (
        a.lower() in CONTRACT_HINTS or b.lower() in CONTRACT_HINTS)


def sanitize(query):
    """Turn arbitrary user text into a safe FTS5 query (quoted tokens joined by OR), or '' when nothing is searchable.

    Hyphenated and dotted ids such as F00-U43 stay one phrase; the unicode61 tokenizer splits them the same way.
    """
    if not isinstance(query, str):
        return ""
    toks = []
    for m in _TOKEN.finditer(query):
        toks.append(m.group(0))
        if len(toks) >= MAX_TOKENS:
            break
    content = [t for t in toks if t.lower() not in STOPWORDS and t.lower() not in CONTRACT_HINTS]
    terms = content or toks
    parts = ['"%s"' % t.replace('"', '""') for t in terms]
    if PHRASE_ON and content and not any(t.lower() in CONTRACT_HINTS for t in toks):
        parts += ['"%s"' % (a + " " + b).replace('"', '""') for a, b in zip(toks, toks[1:]) if _phrase_ok(a, b, terms)]
    return " OR ".join(dict.fromkeys(parts))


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
    bonus = " - CASE WHEN c.source_kind = 'contract' THEN %s ELSE 0 END" % CONTRACT_BONUS if contract_intent(query) else ""
    sql = ("SELECT c.*, bm25(chunks_fts, %s)%s AS rank FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
           "WHERE %s ORDER BY rank, c.id LIMIT ?" % (", ".join(str(w) for w in BM25_WEIGHTS), bonus, " AND ".join(where)))
    rows = db.execute(sql, args + [max(limit * OVERFETCH, POOL)]).fetchall()
    rows = _rerank(rows)
    out, seen = [], set()
    for r in rows:
        key = (r["source_file"], r["section_path"])
        if key in seen:
            continue
        seen.add(key)
        if len(out) >= limit:
            break
        d = _row(r, with_body=not snippet)
        d["_text"] = " ".join((r["title"], r["section_path"], r["body"], r["keys"])).lower()
        if snippet:
            d["snippet"] = _snippet(r["body"])
        d["score"] = round(-r["rank"], 6)
        out.append(d)
    return out


def doc_prior(source_file):
    """1.0 for reference docs, below 1.0 for logs, proposals and generated reference (still findable, ranked after)."""
    return 0.0 if any(source_file.startswith(p) for p in LOW_PRIOR) else 1.0


def _rerank(rows):
    """Order BM25 rows by bm25 scaled by the document-kind prior (bm25 is negative: a larger magnitude is better)."""
    if not PRIOR_W or not rows:
        return rows
    scored = [(r["rank"] * (1 - PRIOR_W * (1 - doc_prior(r["source_file"]))), r["id"], r) for r in rows]
    scored.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in scored]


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


def _has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def unit_candidates(ref):
    """Spellings of a unit id that map to the stored form: 'F00-U43', 'f00:u43', 'F04-U02' (stored F04:F04-U02)."""
    ref = (ref or "").strip()
    cands = [ref, ref.upper(), ref.upper().replace("-", ":", 1)]
    m = re.match(r"^(F\d\d)[-:](.+)$", ref, re.I)
    if m:
        f, rest = m.group(1).upper(), m.group(2).upper()
        cands += ["%s:%s" % (f, rest), "%s:%s-%s" % (f, f, rest)]
    return list(dict.fromkeys(cands))


def _evidence_items(evidence, prs):
    out = []
    for e in evidence:
        item = {"token": e}
        if e == "claim:merged":
            item.update(kind="claim", detail="claim file for this unit says Status: merged")
        elif e == "row:MERGED":
            item.update(kind="row", detail="the work-units row text says MERGED")
        elif e.startswith("pr:#") and e[4:].isdigit():
            n = int(e[4:])
            item.update(kind="pr", number=n, title=prs.get(n, ""),
                        detail="merged api PR #%d: %s" % (n, prs.get(n) or "(title not in the snapshot)"))
        else:
            item.update(kind="other", detail=e)
        out.append(item)
    return out


PROV_KEYS = ("source_file", "section_path", "line_start", "line_end", "status", "declared_status", "commit", "source_kind")


def _prov(t):
    """Provenance of a status answer: where status.json data is indexed. declared_status is None (status.json declares none)."""
    keys = ("source_file", "section_path", "line_start", "line_end", "source_kind")
    d = {k: (t[k] if t else None) for k in keys}
    d["commit"] = t["commit_"] if t else None
    d["declared_status"] = None
    return d


def status_from_index(db, ref, unit_limit=20):
    """Like status_of, but reads the status tables stored in the index. Returns a dict with 'found' (bool).

    Unit status is one of built, in_progress, not_confirmed, undecidable. Unknown refs are not found, never guessed.
    """
    ref = (ref or "").strip()
    if not _has_table(db, "unit_status"):
        return {"ref": ref, "found": False, "error": "index-has-no-status-tables"}
    prs = {n: t for n, t in db.execute("SELECT number, title FROM merged_prs")}
    if re.fullmatch(r"[Ff]\d\d", ref):
        r = db.execute("SELECT * FROM feature_status WHERE feature = ?", (ref.upper(),)).fetchone()
        if not r:
            return {"ref": ref.upper(), "kind": "feature", "found": False}
        info = json.loads(r["info"])
        rows = db.execute("SELECT unit_id, status FROM unit_status WHERE feature = ? AND status != 'built' "
                          "ORDER BY unit_id", (r["feature"],)).fetchall()
        t = db.execute("SELECT section_path, source_kind, source_file, line_start, line_end, commit_sha AS commit_ "
                       "FROM chunks WHERE source_kind = 'status' AND doc_id = ?", ("status:" + r["feature"],)).fetchone()
        return {"ref": r["feature"], "kind": "feature", "found": True, "status": r["status"], "counts": info, **_prov(t),
                "not_built_units": [{"unit_id": u, "status": st} for u, st in rows[:unit_limit]],
                "not_built_total": len(rows)}
    for c in unit_candidates(ref):
        r = db.execute("SELECT * FROM unit_status WHERE unit_id = ?", (c,)).fetchone()
        if r:
            info = json.loads(r["info"])
            t = db.execute("SELECT title, section_path, source_kind, source_file, line_start, line_end, commit_sha AS commit_ "
                           "FROM chunks WHERE source_kind = 'unit' AND doc_id = ?", (r["unit_id"],)).fetchone()
            prov = _prov(t)
            return {"ref": r["unit_id"], "kind": "unit", "found": True, "status": r["status"], "feature": r["feature"],
                    "title": t["title"] if t else "", "evidence": _evidence_items(info.get("evidence", []), prs),
                    "claim": info.get("claim", []), "reasons": info.get("reasons", []),
                    **prov}
    return {"ref": ref, "kind": "unknown", "found": False}


_WORST = ("unconfirmed", "unknown", "proposed", "designed", "mixed", "contract", "built")


def _worst(statuses):
    for s in _WORST:
        if s in statuses:
            return s
    return sorted(statuses)[0] if statuses else "unknown"


def _c(d):
    d["commit"] = d.pop("commit_")
    return d


def related(db, feature, limit=20):
    """Docs, contract operations and units of a feature, plus co-occurring features. Lists are capped by limit."""
    feature = str(feature).upper()
    limit = max(1, min(int(limit), 100))
    like = "%%,%s,%%" % feature
    agg = {}
    for r in db.execute("SELECT doc_id, title, section_path, source_file, source_kind, status, declared_status, line_start, line_end, "
                        "commit_sha FROM chunks WHERE (',' || feature_ids || ',') LIKE ? AND source_kind = 'doc' "
                        "ORDER BY source_file, line_start, id", (like,)):
        a = agg.setdefault((r["source_kind"], r["source_file"], r["doc_id"]), dict(
            doc_id=r["doc_id"], title=r["title"], source_file=r["source_file"], source_kind=r["source_kind"],
            section_path=r["section_path"],
            declared_status=r["declared_status"], line_start=r["line_start"], line_end=r["line_end"],
            commit=r["commit_sha"], chunks=0, _st=set()))
        a["chunks"] += 1
        a["_st"].add(r["status"])
        a["line_end"] = max(a["line_end"], r["line_end"])
    docs = []
    for k in sorted(agg):
        a = agg[k]
        a["status"] = _worst(a.pop("_st"))
        docs.append(a)
    ops = [_c(dict(r)) for r in db.execute(
        "SELECT chunk_id, doc_id, title, section_path, status, declared_status, source_file, line_start, line_end, "
        "source_kind, commit_sha AS commit_ FROM chunks WHERE (',' || feature_ids || ',') LIKE ? AND source_kind = 'contract' "
        "AND doc_id NOT LIKE 'schema:%' ORDER BY source_file, line_start, id", (like,))]
    units = [_c(dict(r)) for r in db.execute(
        "SELECT doc_id AS unit_id, title, section_path, status, declared_status, status_basis, source_kind, source_file, "
        "line_start, line_end, commit_sha AS commit_ "
        "FROM chunks WHERE source_kind = 'unit' AND feature_ids = ? ORDER BY id", (feature,))]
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
    return {"feature": feature, "docs": docs[:limit], "docs_total": len(docs), "operations": ops[:limit],
            "operations_total": len(ops), "units": units[:limit], "units_total": len(units), "chunk_counts": counts,
            "related_features": [f for f, _ in top], "depends_on": sorted(set(deps))}
