"""The four KB tools. Each takes (db, args) and returns (text, structured). ToolError means a tool-level error result."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index"))
import kb_truth as T  # noqa: E402
import search as S  # noqa: E402

MAX_QUERY = 300
SEARCH_DEFAULT, SEARCH_MAX = 5, 20
RELATED_DEFAULT, RELATED_MAX = 10, 30
GET_MAX_CHARS = 20000
REF_MAX = 300
NO_MATCH = "I cannot confirm this is built. No source mentions %s, so I cannot confirm it exists."
NO_MATCH_APART = ("I cannot confirm this is built. No single passage mentions %s together (they occur only in different places), "
                     "so treat the hits below as nearby text, not as proof.")
STATUSES = ["built", "designed", "proposed", "mixed", "contract", "unconfirmed"]
AUDIENCES = ["internal", "customer"]
FEATURE_RX = re.compile(r"[Ff]\d\d")


class ToolError(Exception):
    pass


def _obj(props, required):
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


TOOLS = [
    {"name": "kb_search", "title": "Search the Draqen knowledge base",
     "description": "Ranked keyword search (BM25) over docs, contract operations, work units and feature status. Every hit carries "
                    "source file, section, line range, status and commit, and says when a thing is designed or proposed, not built.",
     "inputSchema": _obj({
         "query": {"type": "string", "minLength": 1, "maxLength": MAX_QUERY, "description": "Words or ids such as F00-U43."},
         "feature": {"type": "string", "pattern": "^[Ff][0-9]{2}$", "description": "Feature id, for example F04."},
         "status": {"type": "string", "enum": STATUSES, "description": "Effective status filter."},
         "audience": {"type": "string", "enum": AUDIENCES},
         "limit": {"type": "integer", "minimum": 1, "maximum": SEARCH_MAX, "default": SEARCH_DEFAULT}}, ["query"])},
    {"name": "kb_get", "title": "Get a document or section",
     "description": "Full document (by doc id or file path), one section ('file#Section'), or one chunk (chunk id). Size-capped with a "
                    "truncation notice.",
     "inputSchema": _obj({"ref": {"type": "string", "minLength": 1, "maxLength": REF_MAX,
                                  "description": "doc id, 'docs/file.md', 'docs/file.md#Section path', or chunk id."}}, ["ref"])},
    {"name": "kb_status", "title": "Build status of a work unit or feature",
     "description": "built, in_progress, not_confirmed or undecidable for a unit (F00-U43) or a feature (F04), with evidence "
                    "(claim, row, PR title). Unknown ids are reported as not found, never guessed.",
     "inputSchema": _obj({"ref": {"type": "string", "minLength": 1, "maxLength": 80, "description": "Unit id or feature id."}}, ["ref"])},
    {"name": "kb_related", "title": "Everything about a feature",
     "description": "Docs, contract operations, work units and build status of a feature, grouped and capped, plus related features.",
     "inputSchema": _obj({"feature": {"type": "string", "pattern": "^[Ff][0-9]{2}$"},
                          "limit": {"type": "integer", "minimum": 1, "maximum": RELATED_MAX, "default": RELATED_DEFAULT}}, ["feature"])},
]


def _args(args, spec):
    """Validate against the tool's inputSchema subset (type, bounds, enum, pattern, required, no extras)."""
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    props = spec["inputSchema"]["properties"]
    for k in args:
        if k not in props:
            raise ToolError("unknown argument %r; allowed: %s" % (k, ", ".join(sorted(props))))
    for k in spec["inputSchema"]["required"]:
        if k not in args:
            raise ToolError("missing required argument %r" % k)
    out = {}
    for k, v in args.items():
        p = props[k]
        if v is None and k not in spec["inputSchema"]["required"]:
            continue
        if p["type"] == "string":
            if not isinstance(v, str):
                raise ToolError("%s must be a string" % k)
            if "\x00" in v:
                raise ToolError("%s must not contain NUL" % k)
            v = v.strip()
            if len(v) < p.get("minLength", 0):
                raise ToolError("%s must not be empty" % k)
            if len(v) > p.get("maxLength", 10 ** 9):
                raise ToolError("%s is too long (%d characters, maximum %d)" % (k, len(v), p["maxLength"]))
            if "enum" in p and v not in p["enum"]:
                raise ToolError("%s must be one of: %s" % (k, ", ".join(p["enum"])))
            if "pattern" in p and not FEATURE_RX.fullmatch(v):
                raise ToolError("%s must look like F04 (F followed by two digits)" % k)
        else:
            if isinstance(v, bool) or not isinstance(v, int):
                raise ToolError("%s must be an integer" % k)
            if not p["minimum"] <= v <= p["maximum"]:
                raise ToolError("%s must be between %d and %d" % (k, p["minimum"], p["maximum"]))
        out[k] = v
    return out


def _item(r):
    d = {k: r.get(k) for k in ("chunk_id", "doc_id", "title", "source_file", "section_path", "line_start", "line_end",
                               "status", "commit", "source_kind", "audience", "feature_ids")}
    d["declared_status"] = r.get("declared_status") or None
    d["truth"] = T.truth_note(r["status"], r["source_file"], r.get("status_basis", ""), r.get("declared_status", ""))
    return d


def _cite(i):
    s = "%s:%s-%s | section: %s | status: %s" % (i["source_file"], i["line_start"], i["line_end"], i["section_path"], i["status"])
    if i.get("declared_status") and i["declared_status"] != i["status"]:
        s += " (declared %s)" % i["declared_status"]
    return s + " | kind: %s | commit: %s" % (i["source_kind"], (i.get("commit") or "")[:12])


def _wrap(prefix, body):
    return (prefix + "\n\n" if prefix else "") + body


def kb_search(db, a):
    limit = a.get("limit", SEARCH_DEFAULT)
    hits = S.search(db, a["query"], feature=a.get("feature"), status=a.get("status"), audience=a.get("audience"), limit=limit)
    items = []
    for h in hits:
        i = _item(h)
        i["snippet"] = h["snippet"]
        i["score"] = h["score"]
        items.append(i)
    missing = S.missing_terms(a["query"], [h["_text"] for h in hits]) if hits else []
    if not items:
        return ("No match in the knowledge base index. Nothing found is not evidence that something is built or not built.",
                {"query": a["query"], "count": 0, "results": []})
    lines = []
    for n, i in enumerate(items, 1):
        lines.append("%d. %s\n   %s\n   %s%s" % (n, i["title"], _cite(i), i["snippet"], ("\n   truth: " + i["truth"]) if i["truth"] else ""))
    prefix = T.prefix_for(items)
    if missing:
        texts = [h["_text"] for h in hits]
        absent = [t for t in missing if not any(S.term_in(t, x) for x in texts)]
        note = (NO_MATCH % ", ".join(absent)) if absent else (NO_MATCH_APART % ", ".join(missing))
        prefix = note + ("\n" + prefix if prefix else "")
    text = _wrap(prefix, "\n".join(lines))
    return text, {"query": a["query"], "count": len(items), "limit": limit, "results": items, "no_match_terms": missing}


def _chunk_text(c):
    return "## %s (%s:%s-%s)\n%s" % (c["section_path"], c["source_file"], c["line_start"], c["line_end"], c["body"])


def kb_get(db, a):
    ref = a["ref"]
    ch = S.get_chunk(db, ref)
    if ch:
        chunks, doc = [ch], {"doc_id": ch["doc_id"], "title": ch["title"], "source_file": ch["source_file"]}
    else:
        doc = S.get_doc(db, ref)
        if not doc:
            return ("Not found: no document, section or chunk matches %r. Use kb_search to find ids." % ref,
                    {"ref": ref, "found": False})
        chunks = doc["chunks"]
    out, used, shown, truncated = [], 0, [], False
    for c in chunks:
        t = _chunk_text(c)
        if used + len(t) > GET_MAX_CHARS:
            truncated = True
            break
        used += len(t) + 2
        out.append(t)
        item = _item(c)
        item["body"] = c["body"]
        shown.append(item)
    if not shown:
        c = chunks[0]
        item = _item(c)
        item["body"] = c["body"][:GET_MAX_CHARS]
        shown.append(item)
        out.append(_chunk_text(dict(c, body=item["body"])))
        truncated = True
    sts = sorted({c["status"] for c in chunks})
    status = S._worst(set(sts))
    first = shown[0]
    head = {"ref": ref, "found": True, "doc_id": doc["doc_id"], "title": doc["title"], "source_file": doc["source_file"],
            "status": status, "chunks_total": len(chunks), "chunks_returned": len(shown), "truncated": truncated,
            "truth": T.truth_note(status, doc["source_file"], "", first.get("declared_status", ""))}
    head["commit"] = first["commit"]
    head["source_kind"] = first["source_kind"]
    head["declared_status"] = first.get("declared_status")
    head["section_path"] = first["section_path"] if len(chunks) == 1 else doc["title"]
    head["line_start"] = min(c["line_start"] for c in chunks)
    head["line_end"] = max(c["line_end"] for c in chunks)
    notice = ("\n\n[truncated: %d of %d chunks shown (limit %d characters). Ask for a section with 'file#Section path' or a chunk id.]"
              % (len(shown), len(chunks), GET_MAX_CHARS)) if truncated else ""
    meta = "%s | %s | status: %s | commit: %s" % (doc["title"], doc["source_file"], status, (first["commit"] or "")[:12])
    return _wrap(T.prefix_for([head]), meta + "\n\n" + "\n\n".join(out) + notice), dict(head, chunks=shown)


STATUS_RULES = ("built: merged-claim, MERGED row or merged api PR title names the unit. in_progress: an open claim and no build "
                "evidence. not_confirmed: no evidence found; this is NOT 'confirmed not built'. undecidable: the evidence "
                "conflicts; no side is picked.")


def kb_status(db, a):
    r = S.status_from_index(db, a["ref"])
    if r.get("error"):
        raise ToolError("this index has no status tables; rebuild it with docs/tools/kb/index/build.py")
    r["rules"] = STATUS_RULES
    ref = r["ref"]
    if not r["found"]:
        r["truth"] = T.CANNOT_CONFIRM
        what = "feature" if r.get("kind") == "feature" else "unit or feature"
        return ("%s\nNo %s %r in the index. Nothing is guessed. Use kb_search to find the id." % (T.CANNOT_CONFIRM, what, ref)), r
    st = r["status"]
    if r["kind"] == "unit":
        ev = "; ".join(e["detail"] for e in r["evidence"]) or "none"
        lines = ["%s (%s): %s" % (ref, r["title"], st), "evidence: " + ev]
        if r.get("claim"):
            lines.append("claim status: " + ", ".join(r["claim"]))
        for x in r.get("reasons", []):
            lines.append("conflict: " + x)
        if st == "built":
            r["truth"] = ""
        elif st == "in_progress":
            r["truth"] = "Work is in progress, not built. " + T.CANNOT_CONFIRM
        elif st == "undecidable":
            r["truth"] = "Undecidable: the evidence conflicts and no side is picked. " + T.CANNOT_CONFIRM
        else:
            r["truth"] = T.CANNOT_CONFIRM + " No evidence was found (not_confirmed is not the same as confirmed not built)."
    else:
        c = r["counts"]
        lines = ["%s: %s. %d units: %d built, %d in progress, %d not confirmed, %d undecidable." % (
            ref, st, c.get("units", 0), c.get("built", 0), c.get("in_progress", 0), c.get("not_confirmed", 0), c.get("undecidable", 0))]
        if r["not_built_units"]:
            lines.append("Not built (%d), first %d: %s" % (r["not_built_total"], len(r["not_built_units"]),
                                                         ", ".join("%s=%s" % (u["unit_id"], u["status"]) for u in r["not_built_units"])))
        r["truth"] = "" if st == "built" else T.CANNOT_CONFIRM + " " + T.NOT_CONFIRMED_RULE
    r["commit_hint"] = "status.json derived from the docs commit recorded in the index meta"
    return _wrap(r["truth"], "\n".join(lines) + "\nsource: docs/tools/kb/status.json\nrules: " + STATUS_RULES), r


def kb_related(db, a):
    limit = a.get("limit", RELATED_DEFAULT)
    r = S.related(db, a["feature"], limit)
    for d in r["docs"] + r["operations"] + r["units"]:
        d["truth"] = T.truth_note(d["status"], d["source_file"], d.get("status_basis", ""), d.get("declared_status", ""))
    st = S.status_from_index(db, a["feature"], unit_limit=0)
    r["build_status"] = {"status": st.get("status", "unknown"), "counts": st.get("counts", {})} if st.get("found") else \
        {"status": "unknown", "counts": {}}
    r["limit"] = limit
    allitems = r["docs"] + r["operations"] + r["units"]
    if not allitems and not r["chunk_counts"]:
        return ("No feature %s content in the index. %s" % (r["feature"], T.CANNOT_CONFIRM), dict(r, found=False))
    bs = r["build_status"]
    lines = ["Feature %s, build status: %s %s" % (r["feature"], bs["status"], bs["counts"] or "")]
    for title, key, total in (("Docs", "docs", "docs_total"), ("Contract operations", "operations", "operations_total"),
                              ("Work units", "units", "units_total")):
        lines.append("%s (%d of %d):" % (title, len(r[key]), r[total]))
        for d in r[key]:
            lines.append("  - %s | %s:%s-%s | status: %s" % (d.get("title") or d.get("unit_id"), d["source_file"], d["line_start"],
                                                           d["line_end"], d["status"]))
    lines.append("Related features: %s" % (", ".join(r["related_features"]) or "none"))
    prefix = T.prefix_for(allitems + ([{"status": "unknown", "truth": T.CANNOT_CONFIRM, "source_file": ""}]
                                      if bs["status"] not in ("built",) else []))
    return _wrap(prefix, "\n".join(lines)), r


HANDLERS = {"kb_search": kb_search, "kb_get": kb_get, "kb_status": kb_status, "kb_related": kb_related}
SPECS = {t["name"]: t for t in TOOLS}


def call(db, name, arguments):
    a = _args(arguments if arguments is not None else {}, SPECS[name])
    text, structured = HANDLERS[name](db, a)
    return T.clean(text), T.clean(structured)
