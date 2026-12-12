#!/usr/bin/env python3
"""Build the engineering knowledge index (SQLite FTS5, BM25) from the docs repo and optional draqen-api contract.

Usage: python3 docs/tools/kb/index/build.py --docs-root . [--api-root PATH [--api-ref REF]] --out PATH.sqlite [--prev PATH]
See docs/tools/kb/index/README.md. Standard library only. Deterministic: no timestamps, sorted inputs.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import hygiene  # noqa: E402
import statusdb  # noqa: E402
import validate_frontmatter as vf  # noqa: E402

BUILDER_VERSION = "4"
SCHEMA_VERSION = "3"
CHUNK_CAP = 1800
STATUSES = ("built", "designed", "proposed", "mixed")
DOC_REPO = "draqen-docs"
API_REPO = "draqen-api"
CSV_REL = "docs/tools/work-units/work-units.csv"
STATUS_REL = "docs/tools/kb/status.json"
CATALOGUE_FILES = ("catalogs-snapshot/README.md", "catalogs-snapshot/permissions.merged.md",
                   "catalogs-snapshot/events.merged.md")

COLUMNS = ("chunk_id", "doc_id", "title", "section_path", "feature_ids", "status", "declared_status", "status_basis", "audience",
           "entitlement", "source_file", "line_start", "line_end", "repo", "commit", "source_kind", "keys", "body")

SCHEMA_SQL = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE files (source_file TEXT PRIMARY KEY, source_kind TEXT NOT NULL, sha256 TEXT NOT NULL, chunks INTEGER NOT NULL,
  redactions INTEGER NOT NULL DEFAULT 0, op_lines INTEGER NOT NULL DEFAULT -1, op_extracted INTEGER NOT NULL DEFAULT -1);
CREATE TABLE chunks (
  id INTEGER PRIMARY KEY, chunk_id TEXT NOT NULL UNIQUE, doc_id TEXT NOT NULL, title TEXT NOT NULL,
  section_path TEXT NOT NULL, feature_ids TEXT NOT NULL, status TEXT NOT NULL, declared_status TEXT NOT NULL,
  status_basis TEXT NOT NULL,
  audience TEXT NOT NULL, entitlement TEXT NOT NULL, source_file TEXT NOT NULL, line_start INTEGER NOT NULL,
  line_end INTEGER NOT NULL, repo TEXT NOT NULL, commit_sha TEXT NOT NULL, source_kind TEXT NOT NULL,
  keys TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE unit_status (unit_id TEXT PRIMARY KEY, feature TEXT NOT NULL, status TEXT NOT NULL, info TEXT NOT NULL);
CREATE TABLE feature_status (feature TEXT PRIMARY KEY, status TEXT NOT NULL, info TEXT NOT NULL);
CREATE TABLE merged_prs (number INTEGER PRIMARY KEY, title TEXT NOT NULL);
CREATE INDEX chunks_doc ON chunks(doc_id);
CREATE INDEX chunks_file ON chunks(source_file);
CREATE TABLE skipped (source_file TEXT NOT NULL, line_start INTEGER NOT NULL, line_end INTEGER NOT NULL, reason TEXT NOT NULL);
CREATE VIRTUAL TABLE chunks_fts USING fts5(title, section_path, body, keys, content='chunks', content_rowid='id',
  tokenize='porter unicode61');
"""


# Tooling docs about the KB itself (the eval questions, the demo script) repeat the demo and eval queries word for word, so they
# would rank first for exactly those queries. They are not product knowledge and are not indexed. Entries are repo-relative
# paths; a trailing slash means a directory. docs/tools/kb/README.md and docs/tools/kb/mcp/README.md stay indexed.
INDEX_EXCLUDE = ("docs/tools/kb/eval/", "docs/tools/kb/DEMO.md")


def excluded(rel):
    return any(rel == e or (e.endswith("/") and rel.startswith(e)) for e in INDEX_EXCLUDE)


def sha256(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def config_hash():
    return sha256("|".join([BUILDER_VERSION, SCHEMA_VERSION, str(CHUNK_CAP), hygiene.HYGIENE_VERSION]))


# ---------------------------------------------------------------- chunking

_SENT = re.compile(r"(?<=[.!?])\s+")
_HEAD = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _split_text(text, cap):
    """Split one over-long line into pieces: sentences first, then words."""
    out, cur = [], ""
    for sent in _SENT.split(text):
        words = [sent]
        if len(sent) > cap:
            words = sent.split(" ")
        for w in words:
            sep = " " if cur else ""
            if cur and len(cur) + len(sep) + len(w) > cap:
                out.append(cur)
                cur = ""
                sep = ""
            cur = cur + sep + w
            while len(cur) > cap:
                out.append(cur[:cap])
                cur = cur[cap:]
    if cur:
        out.append(cur)
    return out


def _units(par, cap):
    """Yield (text, ls, le) units for a paragraph; paragraph text must fit or be split on lines/sentences."""
    text = "\n".join(t for t, _ in par)
    if len(text) <= cap:
        return [(text, par[0][1], par[-1][1])]
    out = []
    for t, n in par:
        if len(t) <= cap:
            out.append((t, n, n))
        else:
            out.extend((p, n, n) for p in _split_text(t, cap))
    return out


def pack(paragraphs, cap=CHUNK_CAP):
    """Pack paragraphs (lists of (text, lineno)) into pieces of at most cap chars: [(body, ls, le)]."""
    pieces = []
    cur, ls, le = [], None, None

    def flush():
        nonlocal cur, ls, le
        if cur:
            pieces.append(("".join(cur), ls, le))
        cur, ls, le = [], None, None

    for par in paragraphs:
        for text, a, b in _units(par, cap):
            sep = "\n\n" if len(par) == 1 or text.count("\n") == 0 else "\n\n"
            if cur and sum(len(x) for x in cur) + len(sep) + len(text) > cap:
                flush()
            if cur:
                cur.append(sep)
            else:
                ls = a
            cur.append(text)
            le = b
    flush()
    return pieces


def paragraphs_of(lines):
    """lines: [(text, lineno)] -> list of paragraphs (blank lines split, except inside code fences)."""
    pars, cur, fence = [], [], False
    for t, n in lines:
        if _FENCE.match(t):
            fence = not fence
        if not fence and not t.strip():
            if cur:
                pars.append(cur)
                cur = []
            continue
        cur.append((t, n))
    if cur:
        pars.append(cur)
    return pars


def chunk_markdown(text, fallback_title, cap=CHUNK_CAP):
    """Return (doc_title, [(section_path, section_occurrence, piece_index, body, ls, le)])."""
    raw = text.split("\n")
    start = 0
    if raw and raw[0].rstrip() == "---":
        for i in range(1, len(raw)):
            if raw[i].rstrip() == "---":
                start = i + 1
                break
    sections = []  # [path, [(text, lineno)]]
    stack = []
    cur = [fallback_title, []]
    sections.append(cur)
    fence = False
    first_h1 = None
    for i in range(start, len(raw)):
        line = raw[i].rstrip("\r")
        if _FENCE.match(line):
            fence = not fence
        m = None if fence else _HEAD.match(line)
        if m:
            level, title = len(m.group(1)), m.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            if level == 1 and first_h1 is None:
                first_h1 = title
            cur = [" > ".join(t for _, t in stack), []]
            sections.append(cur)
        else:
            cur[1].append((line, i + 1))
    seen = {}
    out = []
    for path, lines in sections:
        pieces = pack(paragraphs_of(lines), cap)
        if not pieces:
            continue
        occ = seen.get(path, 0)
        seen[path] = occ + 1
        for k, (body, ls, le) in enumerate(pieces):
            out.append((path, occ, k, body, ls, le))
    return first_h1, out


# ---------------------------------------------------------------- sources

def git(root, *args):
    try:
        r = subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True, check=True)
        return r.stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def rev_parse(root, ref="HEAD"):
    out = git(root, "rev-parse", ref)
    return out.strip() if out else "unknown"


def split_ident(name):
    """'createIssue' -> 'create Issue'; so plain words in a question match an operationId. Ids with digits or dashes are kept as is."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name or "")


def chunk_id(source_file, path, occ, k):
    return sha256("%s\0%s\0%d\0%d" % (source_file, path, occ, k))[:16]


def base_row(**kw):
    row = {c: "" for c in COLUMNS}
    row.update(line_start=0, line_end=0)
    row["declared_status"] = ""
    row.update(kw)
    return row


def doc_declared(rel, fm):
    """Return (declared status, basis): what the owner front matter says, or a path default."""
    st = fm.get("status") if fm else None
    if st in STATUSES:
        return st, "front_matter"
    if rel.startswith(("docs/research/", "docs/spikes/", "docs/review/")):
        return "proposed", "path"
    if rel.startswith(("docs/features/", "docs/data-model/", "docs/adr/", "docs/ui/", "docs/db/", "docs/browser-db/")):
        return "designed", "path"
    return "designed", "default"


def built_evidence(feats, sj):
    """A doc may be 'built' only when it names features and status.json says every one of them is built."""
    if not feats or not sj:
        return False
    fs = sj.get("features") or {}
    return all((fs.get(f) or {}).get("status") == "built" for f in feats)


def doc_status(rel, fm, feats=(), sj=None):
    """Return (effective status, declared status, basis) per docs/build/KB-TRUTH-RULES.md.

    Declared built without evidence is 'unconfirmed': declared built, nothing proves it.
    """
    declared, basis = doc_declared(rel, fm)
    if declared == "built":
        if built_evidence(list(feats), sj):
            return "built", declared, "front_matter+status.json"
        return "unconfirmed", declared, "front_matter:no-evidence"
    return declared, declared, basis


def features_of(fm, rel):
    if fm and isinstance(fm.get("features"), list):
        return sorted({f for f in fm["features"] if re.fullmatch(r"F\d\d", f)})
    return sorted(set(re.findall(r"F\d\d", os.path.basename(rel))))


def doc_rows(rel, text, sj=None):
    block, _err = vf.split_front_matter(text)
    fm = {}
    if block is not None:
        fm, _e = vf.parse_block(block)
    stem = os.path.splitext(os.path.basename(rel))[0]
    h1, pieces = chunk_markdown(text, stem)
    title = fm.get("title") if isinstance(fm.get("title"), str) and fm.get("title") else (h1 or stem)
    doc_id = fm.get("id") if isinstance(fm.get("id"), str) and fm.get("id") else rel[len("docs/"):-3]
    feats = features_of(fm, rel)
    status, declared, basis = doc_status(rel, fm, feats, sj)
    audience = fm.get("audience") if fm.get("audience") in ("internal", "customer") else "internal"
    ent = fm.get("entitlement") if isinstance(fm.get("entitlement"), str) else ""
    rows = []
    for path, occ, k, body, ls, le in pieces:
        rows.append(base_row(chunk_id=chunk_id(rel, path, occ, k), doc_id=doc_id, title=title, section_path=path,
                             feature_ids=",".join(feats), status=status, declared_status=declared, status_basis=basis, audience=audience,
                             entitlement=ent, source_file=rel, line_start=ls, line_end=le, repo=DOC_REPO,
                             source_kind="doc", keys=" ".join([doc_id] + feats), body=body))
    return rows


_PATH_KEY = re.compile(r"^  (?:\"(/[^\"]*)\"|'(/[^']*)'|(/[^\s\"']*?))\s*:\s*(?:\{.*\}\s*)?(?:#.*)?$")
_OP_ID = re.compile(r"^[^#\n]*?[\"']?\boperationId[\"']?\s*:", re.M)
_OP_KEYS = ("operationId", "summary", "description", "x-permissions", "x-cost", "x-entitlement", "x-idempotent")
_METHODS = ("get", "put", "post", "patch", "delete", "head", "options")


def contract_rows(rel, text, kind="contract", on_main=True):
    """Line-based extraction of one chunk per operation and per schema component (no YAML library)."""
    lines = text.split("\n")
    stable = "built"
    for ln in lines[:40]:
        m = re.match(r"^x-draqen-stability:\s*(\S+)", ln)
        if m:
            stable = m.group(1)
    # Mirrors draqen-api: x-draqen-stability: designed means no handler yet. Merged means read from the api main ref;
    # a working-tree read cannot prove that, so those chunks are plain 'contract'.
    status = "designed" if stable == "designed" else ("built" if on_main else "contract")
    basis = "contract:" + ("designed-fragment" if stable == "designed" else ("merged-fragment" if on_main else "unverified-ref"))
    feats = []
    for ln in lines[:6]:
        if ln.startswith("#"):
            feats = sorted(set(re.findall(r"\bF\d\d\b", ln)))
            if feats:
                break
    if not feats:
        feats = sorted(set(re.findall(r"F\d\d", os.path.basename(rel))))
    stem = os.path.splitext(os.path.basename(rel))[0]
    title = "API contract: " + stem
    rows = []
    top, sub, path_key, method = None, None, None, None
    ops = []      # (path, method, start_idx)
    schemas = []  # (name, start_idx)
    marks = []    # boundaries: indices where a block ends
    for i, ln in enumerate(lines):
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        ind = len(ln) - len(ln.lstrip(" "))
        if ind == 0:
            m = re.match(r"^([A-Za-z0-9_-]+):", ln)
            top = m.group(1) if m else None
            sub = None
            marks.append(i)
            continue
        if top == "paths":
            if ind == 2:
                m = _PATH_KEY.match(ln)
                path_key = (m.group(1) or m.group(2) or m.group(3)) if m else None
                method = None
                marks.append(i)
            elif ind == 4 and path_key:
                m = re.match(r"^    [\"']?(get|put|post|patch|delete|head|options)[\"']?\s*:", ln)
                if m:
                    ops.append((path_key, m.group(1), i))
                marks.append(i)
        elif top == "components":
            if ind == 2:
                m = re.match(r"^  ([A-Za-z]+):", ln)
                sub = m.group(1) if m else None
                marks.append(i)
            elif ind == 4 and sub == "schemas":
                m = re.match(r"^    ([A-Za-z0-9_.-]+):", ln)
                if m:
                    schemas.append((m.group(1), i))
                marks.append(i)
    marks = sorted(set(marks))

    def end_of(start):
        for mk in marks:
            if mk > start:
                e = mk
                break
        else:
            e = len(lines)
        while e > start + 1 and not lines[e - 1].strip():
            e -= 1
        return e

    for p, meth, s in ops:
        e = end_of(s)
        block = lines[s:e]
        vals = {}
        for ln in block:
            m = re.match(r"^      (%s):\s*(.*?)\s*(?:#.*)?$" % "|".join(_OP_KEYS), ln)
            if m and m.group(1) not in vals:
                vals[m.group(1)] = m.group(2).strip("\"'")
        tags = re.search(r"^      tags:\s*\[(.*?)\]", "\n".join(block), re.M)
        op_id = vals.get("operationId", "")
        parts = ["%s %s" % (meth.upper(), p)]
        for k in _OP_KEYS:
            if k in vals and vals[k] != "":
                parts.append("%s: %s" % (k, vals[k]))
        if tags:
            parts.append("tags: " + tags.group(1))
        parts.append("fragment: %s (%s)" % (rel, "designed, no handler yet" if status == "designed" else ("merged" if on_main else "contract")))
        body = "\n".join(parts)
        ent = vals.get("x-entitlement", "")
        ent = "none" if ent in ("null", "") else ent
        sp = "%s %s" % (meth.upper(), p)
        rows.append(base_row(chunk_id=chunk_id(rel, sp, 0, 0), doc_id=op_id or ("%s:%s" % (meth, p)),
                             title=vals.get("summary") or op_id or sp, section_path="%s > %s" % (stem, sp),
                             feature_ids=",".join(feats), status=status, status_basis=basis, audience="internal",
                             entitlement=ent, source_file=rel, line_start=s + 1, line_end=e, repo=API_REPO,
                             source_kind=kind, keys=" ".join([op_id, split_ident(op_id)] + feats), body=body))
    for name, s in schemas:
        e = end_of(s)
        raw = [(lines[j], j + 1) for j in range(s, e)]
        for k, (body, ls, le) in enumerate(pack([raw], CHUNK_CAP)):
            rows.append(base_row(chunk_id=chunk_id(rel, "schema " + name, 0, k), doc_id="schema:" + name,
                                 title="Schema " + name, section_path="%s > schema %s" % (stem, name),
                                 feature_ids=",".join(feats), status=status, status_basis=basis,
                                 audience="internal", entitlement="", source_file=rel, line_start=ls,
                                 line_end=le, repo=API_REPO, source_kind=kind, keys=" ".join([name, split_ident(name)] + feats),
                                 body=body))
    return rows


def catalogue_rows(rel, text):
    h1, pieces = chunk_markdown(text, os.path.basename(rel))
    rows = []
    for path, occ, k, body, ls, le in pieces:
        rows.append(base_row(chunk_id=chunk_id(rel, path, occ, k), doc_id="catalogue:" + os.path.basename(rel),
                             title="Catalogue snapshot: " + os.path.basename(rel), section_path=path,
                             feature_ids="", status="contract", status_basis="catalogue:snapshot-not-code-proof",
                             audience="internal", entitlement="", source_file=rel, line_start=ls, line_end=le,
                             repo=API_REPO, source_kind="catalogue", keys=os.path.basename(rel), body=body))
    return rows


def unit_status(sj, uid):
    info = (sj.get("units") or {}).get(uid)
    if not info:
        return "designed", "status.json:absent", "not_confirmed", []
    st = info.get("status", "not_confirmed")
    return ("built" if st == "built" else "designed"), "status.json:" + st, st, info.get("evidence", [])


def unit_rows(csv_text, status_text):
    sj = json.loads(status_text)
    rows = []
    reader = csv.DictReader(csv_text.splitlines(keepends=True))
    prev = 1
    for r in reader:
        end = reader.reader.line_num
        uid, feat = r["id"], r["feature"]
        status, basis, raw, evid = unit_status(sj, uid)
        if raw == "built":
            claim = "Status: built (evidence: %s)." % ", ".join(evid)
        elif raw == "in_progress":
            claim = "Status: in progress, not built. I cannot confirm this is built."
        elif raw == "undecidable":
            claim = "Status: undecidable, the evidence conflicts. I cannot confirm this is built."
        else:
            claim = "Status: not confirmed. I cannot confirm this is built; it is designed in %s." % r.get("source", "")
        body = "\n".join(["Unit %s (feature %s): %s" % (uid, feat, r["title"]), claim,
                          "side: %s, size: %s, days: %s, level: %s" % (r["side"], r["size"], r["days"], r["level"]),
                          "deps: %s" % r["deps"], "paths: %s" % r["paths"], "acceptance: %s" % r["acceptance"],
                          "source: %s" % r["source"]])
        rows.append(base_row(chunk_id=chunk_id(CSV_REL, uid, 0, 0), doc_id=uid, title=r["title"],
                             section_path="%s > %s" % (feat, uid), feature_ids=feat, status=status,
                             status_basis=basis, audience="internal", entitlement="", source_file=CSV_REL,
                             line_start=prev + 1, line_end=end, repo=DOC_REPO, source_kind="unit",
                             keys=" ".join([uid, feat]), body=body))
        prev = end
    for f, v in sorted((sj.get("features") or {}).items()):
        body = "Feature %s status: %s. Units: %d, built: %d, in progress: %d, not confirmed: %d, undecidable: %d.\n" % (
            f, v.get("status"), v.get("units", 0), v.get("built", 0), v.get("in_progress", 0),
            v.get("not_confirmed", 0), v.get("undecidable", 0))
        if v.get("built", 0) != v.get("units", 0):
            body += "For any unit not built, I cannot confirm this is built."
        rows.append(base_row(chunk_id=chunk_id(STATUS_REL, f, 0, 0), doc_id="status:" + f, title="Build status of " + f,
                             section_path="status > " + f, feature_ids=f,
                             status="built" if v.get("status") == "built" else "mixed", status_basis="status.json",
                             audience="internal", entitlement="", source_file=STATUS_REL, line_start=1, line_end=1,
                             repo=DOC_REPO, source_kind="status", keys=f, body=body))
    return rows


def hygiene_filter(rows, source_file):
    """Redact local paths in place; drop chunks that look like secrets. Returns (rows, skipped, redactions)."""
    keep, skipped, red = [], [], 0
    for r in rows:
        for f in ("title", "section_path", "body", "keys", "doc_id"):
            r[f], n = hygiene.redact_paths(r[f])
            red += n
        reasons = hygiene.scan(r["body"] + "\n" + r["title"] + "\n" + r["section_path"])
        if reasons:
            skipped.append((source_file, r["line_start"], r["line_end"], ",".join(reasons)))
        else:
            keep.append(r)
    return keep, skipped, red


def contract_stats(rel, text, rows):
    lines = len(_OP_ID.findall(text))
    got = sum(1 for r in rows if not r["doc_id"].startswith("schema:"))
    return lines, got


# ---------------------------------------------------------------- inputs

class ApiSource:
    def __init__(self, root, ref):
        self.root, self.ref = root, ref
        self.commit = rev_parse(root, ref or "HEAD")

    def list(self):
        if self.ref:
            out = git(self.root, "ls-tree", "-r", "--name-only", self.ref, "--", "contract", "catalogs-snapshot") or ""
            names = out.split("\n")
        else:
            names = []
            for d in ("contract", "catalogs-snapshot"):
                for base, dirs, files in os.walk(os.path.join(self.root, d)):
                    dirs.sort()
                    names += [os.path.relpath(os.path.join(base, f), self.root).replace(os.sep, "/") for f in files]
        wanted = [n for n in names if (n.startswith("contract/") and n.endswith(".yaml") and n.count("/") == 1
                                       and not n.startswith("contract/_") and n != "contract/breaking-allow.yaml"
                                       and n != "contract/common.yaml")
                  or n in CATALOGUE_FILES]
        return sorted(wanted)

    def read(self, rel):
        if self.ref:
            return git(self.root, "show", "%s:%s" % (self.ref, rel)) or ""
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()


def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", "replace")


def collect(docs_root, api):
    """Return sorted list of (key, kind, sha, loader) where loader() -> rows."""
    items = []
    csv_p, st_p = os.path.join(docs_root, CSV_REL), os.path.join(docs_root, STATUS_REL)
    sj = None
    if os.path.exists(st_p):
        try:
            sj = json.loads(read_text(st_p))
        except ValueError:
            sj = None
    for rel in vf.list_docs(docs_root):
        if excluded(rel):
            continue
        text = read_text(os.path.join(docs_root, rel))
        blk, _e = vf.split_front_matter(text)
        fm = vf.parse_block(blk)[0] if blk is not None else {}
        ev = "1" if built_evidence(features_of(fm, rel), sj) else "0"
        items.append((rel, "doc", sha256(ev + "\0" + text), (lambda r=rel, t=text: doc_rows(r, t, sj)), None))
    if os.path.exists(csv_p) and os.path.exists(st_p):
        ct, stx = read_text(csv_p), read_text(st_p)
        items.append((CSV_REL, "unit", sha256(ct + "\0" + stx), (lambda: unit_rows(ct, stx)), None))
    if api:
        for rel in api.list():
            text = api.read(rel)
            if rel.startswith("contract/"):
                items.append(("api:" + rel, "contract", sha256(("main\0" if api.ref else "tree\0") + text), (lambda r=rel, t=text: contract_rows(r, t, on_main=bool(api.ref))), text))
            else:
                items.append(("api:" + rel, "catalogue", sha256(text), (lambda r=rel, t=text: catalogue_rows(r, t)), None))
    return sorted(items, key=lambda x: x[0])


# ---------------------------------------------------------------- build

def _file_key(kind, sf):
    if kind in ("contract", "catalogue"):
        return "api:" + sf
    if kind in ("unit", "status"):
        return CSV_REL
    return sf


def load_prev(path, cfg):
    """Return {key: (sha, rows, skipped)} from a previous index, or {}."""
    if not path or not os.path.exists(path):
        return {}
    try:
        db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        meta = dict(db.execute("SELECT key, value FROM meta"))
        if meta.get("config_hash") != cfg:
            return {}
        prev = {}
        cols = ", ".join("commit_sha" if c == "commit" else c for c in COLUMNS)
        for key, sha, _kind, red, ol, oe in db.execute(
                "SELECT source_file, sha256, source_kind, redactions, op_lines, op_extracted FROM files"):
            prev[key] = [sha, [], [], (red, ol, oe)]
        for row in db.execute("SELECT %s FROM chunks ORDER BY id" % cols):
            r = dict(zip(COLUMNS, row))
            prev_key = _file_key(r["source_kind"], r["source_file"])
            if prev_key in prev:
                prev[prev_key][1].append(r)
        for sf, ls, le, reason in db.execute("SELECT source_file, line_start, line_end, reason FROM skipped"):
            k = _file_key("contract" if sf.startswith(("contract/", "catalogs-snapshot/")) else "doc", sf)
            if k in prev:
                prev[k][2].append((sf, ls, le, reason))
        db.close()
        return prev
    except sqlite3.Error:
        return {}


def build(docs_root, out, api_root=None, api_ref=None, prev_path=None, commit=None, log=sys.stderr):
    docs_root = os.path.abspath(docs_root)
    api = ApiSource(os.path.abspath(api_root), api_ref) if api_root else None
    docs_commit = commit or rev_parse(docs_root)
    cfg = config_hash()
    prev = load_prev(prev_path, cfg)
    items = collect(docs_root, api)
    all_rows, all_skipped, files = [], [], []
    reused = rebuilt = 0
    mismatches = []
    for key, kind, sha, loader, ctext in items:
        if key in prev and prev[key][0] == sha:
            rows, skipped, (red, ol, oe) = prev[key][1], prev[key][2], prev[key][3]
            reused += 1
        else:
            raw = loader()
            ol = oe = -1
            if ctext is not None:
                ol, oe = contract_stats(key, ctext, raw)
            rows, skipped, red = hygiene_filter(raw, key[4:] if key.startswith("api:") else key)
            rebuilt += 1
        if ol != oe:
            mismatches.append("%s:operationId=%d,extracted=%d" % (key[4:], ol, oe))
            print("WARNING: %s has %d operationId lines but %d extracted operations" % (key, ol, oe), file=log)
        files.append((key, kind, sha, len(rows), red, ol, oe))
        all_rows.extend(rows)
        all_skipped.extend(skipped)
    for r in all_rows:
        r["declared_status"] = r["declared_status"] or r["status"]
        r["commit"] = api.commit if (api and r["repo"] == API_REPO) else docs_commit
    all_rows.sort(key=lambda r: (r["source_file"], r["line_start"], r["line_end"], r["chunk_id"]))
    all_skipped.sort()
    ids = [r["chunk_id"] for r in all_rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate chunk_id produced; chunking is not stable")
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript("PRAGMA page_size=16384; PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;")
    db.executescript(SCHEMA_SQL)
    db.executemany("INSERT INTO files VALUES (?,?,?,?,?,?,?)", files)
    cols = ", ".join("commit_sha" if c == "commit" else c for c in COLUMNS)
    db.executemany("INSERT INTO chunks (id, %s) VALUES (?, %s)" % (cols, ",".join("?" * len(COLUMNS))),
                   [(i + 1,) + tuple(r[c] for c in COLUMNS) for i, r in enumerate(all_rows)])
    db.executemany("INSERT INTO skipped VALUES (?,?,?,?)", all_skipped)
    statusdb.write(db, docs_root)
    db.execute("INSERT INTO chunks_fts(rowid, title, section_path, body, keys) "
               "SELECT id, title, section_path, body, keys FROM chunks ORDER BY id")
    db.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('optimize')")
    counts = {}
    for r in all_rows:
        counts[r["source_kind"]] = counts.get(r["source_kind"], 0) + 1
    srcs = {}
    for _k, kind, _s, _n, _r, _a, _b in files:
        srcs[kind] = srcs.get(kind, 0) + 1
    meta = {
        "schema_version": SCHEMA_VERSION, "builder_version": BUILDER_VERSION, "config_hash": cfg,
        "chunk_cap": str(CHUNK_CAP), "docs_repo": DOC_REPO, "docs_commit": docs_commit,
        "api_repo": API_REPO, "api_commit": api.commit if api else "", "api_included": "yes" if api else "no",
        "source_files": json.dumps(srcs, sort_keys=True), "chunks_by_kind": json.dumps(counts, sort_keys=True),
        "chunks_total": str(len(all_rows)), "skipped_total": str(len(all_skipped)),
        "hygiene_version": hygiene.HYGIENE_VERSION,
        "path_redactions_total": str(sum(f[4] for f in files)),
        "contract_op_mismatches": json.dumps(sorted(mismatches)),
        "contract_ops_total": str(sum(f[6] for f in files if f[6] >= 0)),
    }
    db.executemany("INSERT INTO meta VALUES (?,?)", sorted(meta.items()))
    db.commit()
    db.close()
    os.replace(tmp, out)
    print("chunks=%d skipped=%d files=%d reused=%d rebuilt=%d api=%s" % (
        len(all_rows), len(all_skipped), len(files), reused, rebuilt, meta["api_included"]), file=log)
    return meta


def dump_hash(path):
    """Hash of the logical content of every table (used by tests and CI to prove determinism)."""
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    h = hashlib.sha256()
    for t in ("meta", "files", "chunks", "skipped", "unit_status", "feature_status", "merged_prs"):
        for row in db.execute("SELECT * FROM %s ORDER BY 1, 2, 3, 4" % t if t == "skipped" else "SELECT * FROM %s ORDER BY 1" % t):
            h.update(repr(row).encode("utf-8"))
    for row in db.execute("SELECT rowid, title, section_path, body, keys FROM chunks_fts ORDER BY rowid"):
        h.update(repr(row).encode("utf-8"))
    for term in ("api", "status", "unit"):
        for row in db.execute("SELECT rowid, bm25(chunks_fts) FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY rowid", (term,)):
            h.update(repr(row).encode("utf-8"))
    db.close()
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docs-root", default=".")
    ap.add_argument("--api-root", help="draqen-api checkout (optional)")
    ap.add_argument("--api-ref", help="read the api repo at this git ref instead of the working tree (for example origin/main)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--prev", help="previous index to reuse unchanged files from (default: existing --out)")
    ap.add_argument("--commit", help="docs commit to record (default: git rev-parse HEAD)")
    ap.add_argument("--hash", action="store_true", help="print the logical dump hash of the result")
    a = ap.parse_args(argv)
    prev = a.prev or (a.out if os.path.exists(a.out) else None)
    build(a.docs_root, a.out, a.api_root, a.api_ref, prev, a.commit)
    if a.hash:
        print(dump_hash(a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
