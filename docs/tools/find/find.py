#!/usr/bin/env python3
"""Deterministic docs finder for draqen-docs. Standard library only, no network, no LLM.

Subcommands: unit, atom, rule, decision, table, owner, claim, grep, where.
Prints file:line, the owning section heading and a short excerpt. Output is stable
(sorted, ranked by fixed rules) and capped at about 40 lines unless --all is given.
Uses ripgrep as a prefilter when it is installed (FIND_NO_RG=1 forces the pure-python
path); both paths return identical results.

Examples:
  python3 docs/tools/find/find.py where idempotency rule
  python3 docs/tools/find/find.py unit F10-92
  python3 docs/tools/find/find.py atom sla.policy.manage
  python3 docs/tools/find/find.py table kb_feedback
"""
import argparse
import bisect
import fnmatch
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UNITS_JSON = "docs/tools/work-units/work-units.json"
STATUS_JSON = "docs/tools/kb/status.json"
PRS_JSON = "docs/tools/kb/merged-prs.json"
CLAIMS_DIR = "docs/build/claims"
LANES_MD = "docs/build/PARALLEL-LANES.md"
PERM_YAML = "docs/catalogs/permissions.merged.yaml"
PERM_MD = "docs/catalogs/permissions.merged.md"
DECISION_FILES = [
    "docs/features/DECISIONS-ANSWERED.md",
    "docs/features/DECISIONS-FDOCS.md",
    "docs/build/CEO-BOARD.md",
]
DEFAULT_LINES = 40
STOPWORDS = {"the", "a", "an", "of", "in", "to", "for", "is", "what", "where", "how", "and", "or", "on", "with", "does", "do"}
SCOPES = {
    "features": ["docs/features"],
    "data-model": ["docs/data-model"],
    "ui": ["docs/ui"],
    "build": ["docs/build"],
}
CORE_DIRS = ["docs/features", "docs/data-model", "docs/ui", "docs/build", "docs/catalogs", "docs/adr"]
EXTRA_DIRS = ["docs/review", "docs/spikes", "docs/browser-db", "docs/db", "docs/research", "docs/diagrams"]
SCOPE_RANK = {"docs/features": 0, "docs/data-model": 0, "docs/catalogs": 1, "docs/ui": 1, "docs/adr": 2, "docs/build": 3}
NOISE = ("docs/build/lanes/", "docs/build/WAVE", "docs/build/SKIP-LIST", "docs/build/SEQUENCE", "docs/review", "docs/spikes",
         "docs/features/INTEGRATION-REPORT", "docs/features/DECISIONS-ANSWERED", "docs/features/DECISIONS-FDOCS", "HANDOFF.md", "TODO.md", "ROADMAP.md")


class Docs:
    def __init__(self, root):
        self.root = root
        self._lines = {}
        self._heads = {}
        self._units = None
        self._status = None
        self.use_rg = shutil.which("rg") is not None and not os.environ.get("FIND_NO_RG")

    def path(self, rel):
        return os.path.join(self.root, rel)

    def exists(self, rel):
        return os.path.exists(self.path(rel))

    def lines(self, rel):
        if rel not in self._lines:
            try:
                with open(self.path(rel), encoding="utf-8", errors="replace") as f:
                    self._lines[rel] = f.read().split("\n")
            except OSError:
                self._lines[rel] = []
        return self._lines[rel]

    def headings(self, rel):
        if rel not in self._heads:
            out, fence = [], False
            for i, ln in enumerate(self.lines(rel), 1):
                if ln.lstrip().startswith("```"):
                    fence = not fence
                    continue
                if not fence and ln.startswith("#"):
                    m = re.match(r"^(#{1,6})\s+(.*\S)", ln)
                    if m:
                        out.append((i, len(m.group(1)), m.group(2)))
            self._heads[rel] = (out, [h[0] for h in out])
        return self._heads[rel]

    def section(self, rel, line):
        heads, idx = self.headings(rel)
        k = bisect.bisect_right(idx, line) - 1
        if k < 0:
            return "(top)"
        text = re.sub(r"[`*]", "", heads[k][2])
        return text if len(text) <= 70 else text[:67] + "..."

    def files(self, dirs, exts=(".md",)):
        out = []
        for d in dirs:
            p = self.path(d)
            if os.path.isfile(p):
                out.append(d)
                continue
            for dp, dn, fn in os.walk(p):
                dn.sort()
                for n in sorted(fn):
                    if n.endswith(exts):
                        out.append(os.path.relpath(os.path.join(dp, n), self.root))
        return sorted(set(out))

    def scope_files(self, scope=None):
        if scope in SCOPES:
            return self.files(SCOPES[scope])
        if scope == "all":
            files = self.files(CORE_DIRS + EXTRA_DIRS)
        else:
            files = self.files(CORE_DIRS)
        top = [f for f in sorted(glob.glob(self.path("docs/*.md")))]
        files += [os.path.relpath(f, self.root) for f in top]
        files += [f for f in ("CLAUDE.md", "HANDOFF.md", "TODO.md", "ROADMAP.md", "README.md") if self.exists(f)]
        return sorted(set(files))

    def search(self, literals, files, strict=None, ci=True):
        """Return sorted (rel, line, text) for lines containing any literal and matching `strict`."""
        lits = [x for x in literals if x]
        if not lits or not files:
            return []
        flags = re.I if ci else 0
        pre = re.compile("|".join(re.escape(x) for x in lits), flags)
        rx = re.compile(strict, flags) if strict else None
        raw = []
        if self.use_rg:
            try:
                cmd = ["rg", "-n", "--no-heading", "--with-filename", "--no-config", "--color", "never", "-F"]
                cmd += ["-i"] if ci else []
                for x in lits:
                    cmd += ["-e", x]
                cmd.append("--")
                for i in range(0, len(files), 400):
                    p = subprocess.run(cmd + files[i:i + 400], cwd=self.root, capture_output=True, text=True,
                                       errors="replace", timeout=60)
                    for ln in p.stdout.split("\n"):
                        m = re.match(r"^(.*?):(\d+):(.*)$", ln)
                        if m:
                            raw.append((m.group(1), int(m.group(2)), m.group(3)))
            except (OSError, subprocess.SubprocessError):
                raw = None
        else:
            raw = None
        if raw is None:
            raw = []
            for rel in files:
                for i, ln in enumerate(self.lines(rel), 1):
                    if pre.search(ln):
                        raw.append((rel, i, ln))
        out = [(r, n, t) for r, n, t in raw if (rx is None or rx.search(t))]
        return sorted(set(out))

    def units(self):
        if self._units is None:
            try:
                with open(self.path(UNITS_JSON), encoding="utf-8") as f:
                    self._units = json.load(f)["units"]
            except (OSError, ValueError, KeyError):
                self._units = []
        return self._units

    def status(self):
        if self._status is None:
            try:
                with open(self.path(STATUS_JSON), encoding="utf-8") as f:
                    self._status = json.load(f).get("units", {})
            except (OSError, ValueError):
                self._status = {}
        return self._status


def clip(text, n=200, around=None):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= n:
        return text
    start = 0
    if around is not None and around > n // 2:
        start = max(0, around - n // 4)
    out = text[start:start + n]
    return ("..." if start else "") + out.rstrip() + "..."


def hit(d, rel, line, tag=None, text=None, around=None, extra=0, width=200):
    ls = d.lines(rel)
    t = text if text is not None else (ls[line - 1] if 0 < line <= len(ls) else "")
    exc = [clip(t, width, around)]
    if extra and not t.lstrip().startswith("|"):
        for k in range(line, min(len(ls), line + extra)):
            nxt = ls[k]
            if not nxt.strip() or nxt.startswith("#"):
                break
            exc.append(clip(nxt, width))
    h = {"file": rel, "line": line, "section": d.section(rel, line), "excerpt": exc}
    if tag:
        h["tag"] = tag
    return h


def result(cmd, query, summary=None, hits=None, notes=None, matched=True):
    return {"command": cmd, "query": query, "matched": matched, "summary": summary or [],
            "hits": hits or [], "notes": notes or []}


# ---------------------------------------------------------------- lanes

def lane_info(d):
    """feature base id -> lane letter, lane letter -> person, from PARALLEL-LANES.md."""
    feat, person, src = {}, {}, {}
    for i, ln in enumerate(d.lines(LANES_MD), 1):
        m = re.match(r"^\|\s*(A|B|C|D|E|F|UI)\s*\|[^|]*\|([^|]*)\|", ln)
        if m:
            for f in re.findall(r"\bF(\d{2})\b", m.group(2)):
                feat.setdefault("F" + f, m.group(1))
            src[m.group(1)] = i
        m = re.match(r"^\|\s*(\w+)\s*\|\s*(?:lane\s+(\w+)|(UI) lane)", ln)
        if m:
            person[m.group(2) or m.group(3)] = m.group(1)
    return feat, person, src


def base_feature(f):
    return f[:3].upper()


# ---------------------------------------------------------------- units

def norm_id(s):
    return s.strip().upper().replace(":", "-")


def unit_aliases(u):
    f, local = u["feature"], u["local_id"]
    al = {norm_id(u["id"]), norm_id(f + "-" + local)}
    cands = {local}
    if local.upper().startswith("U-"):
        cands.add(local[2:])
    for c in list(cands):
        if c.upper().startswith(f.upper() + "-"):
            cands.add(c[len(f) + 1:])
    for c in list(cands):
        al.add(norm_id(f + "-" + c))
        m = re.match(r"^(?:U-?)?(\d+)$", c, re.I)
        if m:
            n = m.group(1)
            for v in ("U" + n, "U-" + n, n):
                al.add(norm_id(f + "-" + v))
        if re.match(r"^F\d+", c, re.I):
            al.add(norm_id(c))
            m2 = re.match(r"^(F\d+[a-z]?)-(?:U-?)?(\d+)$", c, re.I)
            if m2:
                al.add(norm_id("%s-U%s" % (m2.group(1), m2.group(2))))
    return al


def find_units(d, q):
    key = norm_id(q)
    keys = {key}
    if key.startswith("U-"):
        keys.add(key[2:])
    out = []
    for u in d.units():
        if keys & unit_aliases(u):
            out.append(u)
    return out


def mention_regex(u):
    forms = set()
    for a in unit_aliases(u):
        forms.add(a)
        forms.add(a.replace("-", ":", 1))
    forms.add(u["id"])
    alts = "|".join(re.escape(x) for x in sorted(forms, key=lambda s: (-len(s), s)))
    return r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])" % alts, sorted(forms)


def claim_files(d, u):
    out = []
    names = {a + ".md" for a in unit_aliases(u)}
    base = os.path.join(d.root, CLAIMS_DIR)
    if os.path.isdir(base):
        for n in sorted(os.listdir(base)):
            if n.upper() in {x.upper() for x in names}:
                out.append(CLAIMS_DIR + "/" + n)
    return out


def claim_summary(d, rel):
    fields = {}
    for ln in d.lines(rel):
        m = re.match(r"^-\s*(Unit|Lane|Session|Date|Branch|Status|PR):\s*(.*)$", ln)
        if m:
            fields[m.group(1)] = m.group(2).strip()
    return fields


def locate_row(d, rel, u, near):
    """The table moves as docs change; find the row by its local id, nearest to the recorded line."""
    pat = re.compile(r"^\|\s*%s\s*\|" % re.escape(u["local_id"]))
    found = [i for i, ln in enumerate(d.lines(rel), 1) if pat.match(ln)]
    if not found:
        return None
    return (rel, min(found, key=lambda i: (abs(i - near), i)))


def cmd_unit(d, q):
    us = find_units(d, q)
    if not us:
        return result("unit", q, ["no unit matches %r (try the table id, e.g. F10:U-F10-92 or F10-92)" % q], matched=False)
    feat, person, _ = lane_info(d)
    summary, hits = [], []
    for u in us:
        lane = feat.get(base_feature(u["feature"]), "?")
        summary.append("unit %s  %s" % (u["id"], clip(u["title"], 110)))
        summary.append("  lane %s (%s) | %s | size %s | %sd | level %s | critical path %s" % (
            lane, person.get(lane, "?"), u["side"], u["size"], u["duration_days"], u["level"],
            "yes" if u["on_critical_path"] else "no"))
        summary.append("  deps: %s%s" % (" ".join(u["deps"]) or "none",
                                          ("  soft: " + " ".join(u["soft_deps"])) if u["soft_deps"] else ""))
        paths = u["paths"]
        summary.append("  files: %s%s" % (clip("; ".join(paths[:4]), 150), " (+%d more)" % (len(paths) - 4) if len(paths) > 4 else ""))
        st = d.status().get(u["id"])
        cf = claim_files(d, u)
        cl = ""
        if cf:
            c = claim_summary(d, cf[0])
            cl = "claim %s: %s" % (os.path.basename(cf[0]), clip(c.get("Status", "?") + (" | " + c["PR"] if "PR" in c else ""), 90))
        else:
            cl = "no claim file"
        summary.append("  status: %s%s | %s" % (
            st["status"] if st else "unknown", " (%s)" % ", ".join(st["evidence"]) if st and st.get("evidence") else "", cl))
        rx, forms = mention_regex(u)
        row_key = None
        m = re.match(r"^(.*):(\d+)$", u.get("source", ""))
        if m:
            rel = "docs/" + m.group(1)
            row_key = locate_row(d, rel, u, int(m.group(2)))
            if row_key:
                hits.append(hit(d, rel, row_key[1], tag="row", width=130))
        fdocs = d.files(["docs/features"])
        ms = d.search(forms, fdocs, rx)
        seen = set()
        n = 0
        for rel, ln, t in ms:
            if (rel, ln) == row_key:
                continue
            key = (rel, d.section(rel, ln))
            if key in seen:
                continue
            seen.add(key)
            n += 1
            if n <= 6:
                hits.append(hit(d, rel, ln, tag="mention", text=t, width=130))
        if n > 6:
            summary.append("  (+%d more feature-doc sections mention it)" % (n - 6))
        logs = d.files(["docs/build/lanes"]) + ["docs/build/CEO-BOARD.md", "docs/features/DECISIONS-ANSWERED.md"]
        k = 0
        for rel, ln, t in d.search(forms, logs, rx):
            if re.search(r"#\d{1,5}\b", t):
                k += 1
                if k <= 3:
                    hits.append(hit(d, rel, ln, tag="pr-hint", text=t, width=130))
    return result("unit", q, summary, hits)


# ---------------------------------------------------------------- claim

def cmd_claim(d, q):
    us = find_units(d, q)
    if not us:
        names = [os.path.basename(x) for x in d.files([CLAIMS_DIR]) if norm_id(os.path.basename(x)[:-3]) == norm_id(q)]
        if not names:
            return result("claim", q, ["no unit or claim file matches %r" % q], matched=False)
    summary, hits = [], []
    for u in us:
        cf = claim_files(d, u)
        st = d.status().get(u["id"])
        summary.append("claim %s: %s" % (u["id"], "file " + ", ".join(os.path.basename(x) for x in cf) if cf else "no claim file in docs/build/claims"))
        for rel in cf:
            c = claim_summary(d, rel)
            summary.append("  Status: %s | Lane: %s | Session: %s" % (c.get("Status", "?"), c.get("Lane", "?"), clip(c.get("Session", "?"), 60)))
            summary.append("  Branch: %s" % c.get("Branch", "?"))
            if "PR" in c:
                summary.append("  PR: %s" % clip(c["PR"], 120))
            hits.append(hit(d, rel, 1, text="", tag="claim"))
        summary.append("  kb status: %s (%s)" % (st["status"] if st else "unknown", ", ".join(st.get("evidence", [])) if st else "-"))
    return result("claim", q, summary, hits)


# ---------------------------------------------------------------- atoms

def cmd_atom(d, q):
    name = q.strip()
    summary, hits = [], []
    ys = d.lines(PERM_YAML)
    found = False
    for i, ln in enumerate(ys, 1):
        if re.match(r'^\s*-\s+id:\s*"%s"\s*$' % re.escape(name), ln) or re.search(r'\{"key":\s*"%s"' % re.escape(name), ln):
            found = True
            block = [ln.strip()]
            if "{" not in ln:
                for nxt in ys[i:i + 14]:
                    if re.match(r"^\s*-\s+id:", nxt):
                        break
                    block.append(nxt.strip())
            kind = "entitlement key" if '"key"' in ln else "permission atom"
            summary.append("%s %s (catalogue %s:%d)" % (kind, name, PERM_YAML, i))
            for b in block[1:]:
                if b.startswith(("description", "plan", "group", "guards", "requires", "member_types")):
                    summary.append("  " + clip(b, 150))
                elif b.startswith("grants"):
                    try:
                        g = json.loads(b.split(":", 1)[1])
                    except ValueError:
                        g = {}
                    ok = ["%s=%s" % (k, v) for k, v in g.items() if v not in ("-", "·", "")]
                    summary.append("  grants: " + (" ".join(ok) or "none"))
            if '"key"' in ln:
                summary.append("  " + clip(ln.strip(), 170))
    md = d.search([name], [PERM_MD], r"^\|\s*`%s`" % re.escape(name))
    for rel, ln, t in md[:2]:
        hits.append(hit(d, rel, ln, tag="catalogue", text=t, width=170))
    add = d.search([name], d.files(["docs/catalogs/addenda"]), None)
    for rel, ln, t in add[:2]:
        hits.append(hit(d, rel, ln, tag="addendum", text=t, width=150))
    if not found and not md:
        return result("atom", q, ["no atom or entitlement key %r in the catalogue" % name], matched=False)
    rx = r"(?<![A-Za-z0-9_.-])%s(?![A-Za-z0-9_]|\.[A-Za-z0-9_])" % re.escape(name)
    use = [x for x in d.search([name], d.files(["docs/features", "docs/data-model", "docs/ui"]), rx)]
    byfile = {}
    for rel, ln, t in use:
        byfile.setdefault(rel, []).append((ln, t))
    order = sorted(byfile, key=lambda r: (-len(byfile[r]), r))
    summary.append("used in %d lines of %d docs: %s" % (len(use), len(order), ", ".join(
        "%s(%d)" % (os.path.basename(r)[:-3][:24], len(byfile[r])) for r in order[:6]) + (" ..." if len(order) > 6 else "")))
    for rel in order[:6]:
        ln, t = byfile[rel][0]
        hits.append(hit(d, rel, ln, tag="uses", text=t, width=150))
    return result("atom", q, summary, hits, ["contract fragments (x-permissions) live in the draqen-api repo (contract/); not searched here"])


# ---------------------------------------------------------------- rules

RULE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+$")


def looks_like_rule(q):
    return bool(RULE_RE.match(q)) and any(c.isdigit() for c in q)


def rule_hits(d, rid, files):
    cands = [rid]
    m = re.match(r"^(.*\d)([a-z])$", rid)
    suffix = None
    if m:
        cands.append(m.group(1))
        suffix = m.group(2)
    for c in cands:
        rx = r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9])" % re.escape(c)
        defrx = re.compile(r"^[\s|>*\-\d.#]*[*`_]*%s(?![A-Za-z0-9])" % re.escape(c), re.I)
        allhits = d.search([c], files, rx)
        defs = [h for h in allhits if defrx.match(h[2]) or (h[2].startswith("#") and re.search(rx, h[2], re.I))]
        if allhits:
            return c, suffix, defs, [h for h in allhits if h not in defs]
    return rid, suffix, [], []


def cmd_rule(d, q, files=None, cmd="rule"):
    rid = q.strip()
    scope = files or d.scope_files()
    c, suffix, defs, others = rule_hits(d, rid, scope)
    if not defs and not others and not files:
        c, suffix, defs, others = rule_hits(d, rid, d.scope_files("all"))
    if not defs and not others:
        return result(cmd, q, ["no definition or mention of %r" % rid], matched=False)
    defs = sorted(defs, key=lambda h: (0 if h[0].startswith(("docs/features/F", "docs/data-model", "docs/catalogs/events", "docs/catalogs/perm")) else 1, h[0], h[1]))
    hits = []
    for rel, ln, t in defs:
        pos = None
        if suffix:
            m = re.search(r"\(%s\)" % suffix, t)
            pos = m.start() if m else None
        h = hit(d, rel, ln, tag="defines", text=t, around=pos, extra=2, width=230)
        hits.append(h)
    if not defs:
        for rel, ln, t in others[:3]:
            hits.append(hit(d, rel, ln, tag="mention", text=t, width=200))
    summary = ["%s %s: %d defining line(s), %d other mention(s)%s" % (
        cmd, rid, len(defs), len(others), "" if c == rid else " (suffix %r resolved via %s)" % (suffix, c))]
    if defs and others:
        files_m = sorted({r for r, _, _ in others})
        summary.append("  also mentioned in: " + ", ".join(os.path.basename(x) for x in files_m[:6]) + (" ..." if len(files_m) > 6 else ""))
    return result(cmd, q, summary, hits)


# ---------------------------------------------------------------- grep / ranking

def terms_of(words):
    out = []
    for w in words:
        for t in re.split(r"\s+", w.strip()):
            t = t.strip(",.;:()[]\"'")
            if t and t.lower() not in STOPWORDS and t.lower() not in [x.lower() for x in out]:
                out.append(t)
    return out


def scope_priority(rel):
    if rel.startswith(NOISE):
        return 5
    for k, v in SCOPE_RANK.items():
        if rel.startswith(k + "/"):
            return v
    return 1 if rel.startswith("docs/") and rel.count("/") == 1 else 3


GENERIC = {"rule", "rules", "table", "tables", "doc", "docs", "size", "field", "fields", "atom", "atoms", "ownership", "owner", "budget", "limit"}
FEATURE_TOKEN = re.compile(r"^F\d{2}[a-z]?$", re.I)


def ranked(d, words, files, require_all=False):
    allterms = terms_of(words)
    feats = [t.lower() for t in allterms if FEATURE_TOKEN.match(t)]
    terms = [t for t in allterms if not FEATURE_TOKEN.match(t)] or allterms
    if not terms:
        return [], allterms
    phrase = " ".join(t.lower() for t in terms) if len(terms) > 1 else ""
    terms = [t[:-1] if len(t) > 4 and t.lower().endswith("s") and not t.lower().endswith("ss") else t
             for t in terms if len(t) > 1] or terms
    low = [t.lower() for t in terms]
    raw = d.search(terms + ([phrase] if phrase else []), files)
    df = [0] * len(low)
    for _, _, t in raw:
        tl = t.lower()
        for i, x in enumerate(low):
            if x in tl:
                df[i] += 1
    n = max(len(raw), 1)
    idf = [math.log(1.0 + n / max(c, 1)) * (0.2 if low[i] in GENERIC else 1.0) for i, c in enumerate(df)]
    word = [re.compile(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(x)) for x in low]
    secs = {}
    for rel, ln, t in raw:
        tl = t.lower()
        matched = [i for i, x in enumerate(low) if x in tl]
        key = (rel, d.section(rel, ln))
        s = secs.setdefault(key, {"terms": set(), "cnt": [0] * len(low), "best": None, "bn": -1e9})
        for i in matched:
            s["terms"].add(i)
            s["cnt"][i] += 1
        sc = sum(idf[i] for i in matched) * (1.5 if len(matched) > 1 else 1.0)
        sc += 0.5 * sum(idf[i] for i in matched if word[i].search(tl))
        sc += 1.5 * sum(idf[i] for i in matched if re.search(r"(?:^[\s>*|\-\d.]*|\*\*|`)%s" % re.escape(low[i]), tl))
        sc += 8 * sum(idf[i] for i in matched if re.match(r"^\s*(?:[-*]|\d+\.)\s+\*\*%s" % re.escape(low[i]), tl))
        if phrase and re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(phrase), tl):
            sc += 12
        sc += sum(idf[i] * 0.8 * min(tl.count(low[i]) - 1, 4) for i in matched)
        sc -= min(len(t), 4000) / 8000.0
        if sc > s["bn"]:
            s["best"], s["bn"] = (ln, t, tl), sc
    out = []
    for (rel, sec), s in secs.items():
        if require_all and len(s["terms"]) < len(low):
            continue
        ln, t, tl = s["best"]
        head = sec.lower()
        base = os.path.basename(rel).lower()
        score = s["bn"]
        score += sum(idf[i] * (1 + math.log(1 + s["cnt"][i])) * 0.4 for i in s["terms"])
        core = [i for i in range(len(low)) if low[i] not in GENERIC] or list(range(len(low)))
        score += 4 * len(low) * all(i in s["terms"] for i in core)
        score += sum(idf[i] * 1.5 for i, x in enumerate(low) if x in head)
        score += sum(idf[i] for i, x in enumerate(low) if x in base)
        score += sum(14 for f in feats if base.startswith(f))
        score -= scope_priority(rel) * 0.4
        first = min((tl.find(x) for x in low + ([phrase] if phrase else []) if x and x in tl), default=0)
        out.append((-score, rel, ln, t, first))
    out.sort(key=lambda r: (round(r[0], 6), r[1], r[2]))
    return out, allterms


def cmd_grep(d, words, scope=None, limit=14, cmd="grep", files=None, require_all=False):
    rows, terms = ranked(d, words, files or d.scope_files(scope), require_all)
    if not rows:
        return result(cmd, " ".join(words), ["no matches for %s%s" % (" ".join(terms) or "(empty)", " in scope " + scope if scope else "")], matched=False)
    hits, seen = [], {}
    for _, rel, ln, t, pos in rows:
        if seen.get(rel, 0) >= 2:
            continue
        seen[rel] = seen.get(rel, 0) + 1
        hits.append(hit(d, rel, ln, text=t, around=pos, width=190))
        if len(hits) >= limit:
            break
    summ = ["grep %s%s: top %d section(s), at most 2 per file, of %d file(s) (%d section(s) matched)" % (
        " ".join(terms), " [scope %s]" % scope if scope else "", len(hits), len({r[1] for r in rows}), len(rows))]
    return result(cmd, " ".join(words), summ, hits)


def cmd_decision(d, words, scope=None):
    q = " ".join(words)
    files = [f for f in DECISION_FILES if d.exists(f)] + d.files(["docs/build/lanes"])
    files = [f for f in files if f.endswith("DECISIONS.md") or f in DECISION_FILES]
    if len(words) == 1 and looks_like_rule(words[0]):
        r = cmd_rule(d, words[0], files=files, cmd="decision")
        if r["matched"]:
            return r
    r = cmd_grep(d, words, files=files, cmd="decision", require_all=len(terms_of(words)) <= 3)
    if not r["matched"]:
        r = cmd_grep(d, words, files=files, cmd="decision")
    return r


# ---------------------------------------------------------------- tables

def cmd_table(d, q):
    name = q.strip().strip("`")
    summary, hits = [], []
    hrx = re.compile(r"^#{2,6}\s+.*`%s`" % re.escape(name))
    for rel in d.files(["docs/data-model"]):
        for ln, lvl, text in d.headings(rel)[0]:
            if hrx.match("#" * lvl + " " + text.replace("`", "`")) or re.search(r"`%s`" % re.escape(name), text):
                hits.append(hit(d, rel, ln, tag="definition", extra=1, width=190))
    ddl = d.search([name], d.files(["docs/data-model", "docs/db/ddl"], exts=(".md", ".sql")),
                   r"create\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?(?:\w+\.)?\"?%s\"?\b" % re.escape(name))
    for rel, ln, t in ddl[:2]:
        hits.append(hit(d, rel, ln, tag="create", text=t, width=160))
    crx = r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(name)
    if not hits:
        ref = d.search([name], d.files(["docs/data-model"]), crx)
        if not ref:
            return result("table", q, ["no table %r in docs/data-model" % name], matched=False)
        for rel, ln, t in ref[:3]:
            hits.append(hit(d, rel, ln, tag="mention", text=t, width=170))
        return result("table", q, ["table %s: no heading defines it; first mentions:" % name], hits)
    gen = d.files(["docs/db/tables"])
    g = d.search([name], gen, r"^###\s+`%s`" % re.escape(name))
    for rel, ln, t in g[:1]:
        hits.append(hit(d, rel, ln, tag="generated", text=t, width=100))
    users = d.search([name], d.files(["docs/features"]), crx)
    byf = {}
    for rel, ln, t in users:
        byf.setdefault(rel, 0)
        byf[rel] += 1
    order = sorted(byf, key=lambda r: (-byf[r], r))
    summary.append("table %s: %d definition site(s); used by %s" % (name, len(hits), ", ".join(
        "%s(%d)" % (os.path.basename(r).split("-")[0], byf[r]) for r in order[:6]) or "no feature doc"))
    return result("table", q, summary, hits)


# ---------------------------------------------------------------- owner

def cmd_owner(d, q):
    feat, person, src = lane_info(d)
    p = q.strip().replace("<DRAQEN_ROOT>/", "").strip("/")
    summary, hits = [], []
    lane = None
    m = re.match(r"^docs/build/lanes/([A-F])/", p)
    if m:
        lane, why = m.group(1), "lane log directory"
    m2 = re.search(r"(?:^|/)(F\d{2})[a-z]?(?:-|\b|/)", p)
    if not lane and re.match(r"^docs/features/F\d{2}", p) and m2:
        lane, why = feat.get(m2.group(1)), "feature doc of %s" % m2.group(1)
    if not lane and re.match(r"^(F\d{2})[a-z]?$", p, re.I):
        lane, why = feat.get(p[:3].upper()), "feature id"
    if not lane and re.search(r"(^|/)platform(/|$)", p) and not p.startswith("docs/"):
        lane, why = "A", "platform packages and db/migrations/platform belong to lane A (section 5, 6)"
    summary.append("owner of %s" % p)
    cnt = {}
    for u in d.units():
        for pat in u["paths"]:
            if p and (p in pat or pat in p or fnmatch.fnmatch(p, pat) or fnmatch.fnmatch(pat, p + "*")):
                cnt.setdefault(base_feature(u["feature"]), []).append(u["id"])
                break
    if cnt:
        top = sorted(cnt, key=lambda f: (-len(cnt[f]), f))
        summary.append("  units naming it: " + ", ".join("%s x%d (lane %s)" % (f, len(cnt[f]), feat.get(f, "?")) for f in top[:5]))
        if not lane:
            lane, why = feat.get(top[0]), "most units naming this path are %s" % top[0]
    if not lane:
        return result("owner", q, summary + ["  no owner found; see %s sections 2, 2a, 5" % LANES_MD], matched=False)
    summary.insert(1, "  lane %s (%s): %s" % (lane, person.get(lane, "?"), why))
    for kw, ln in (("2a", None),):
        hits.append(hit(d, LANES_MD, src.get(lane, 1), tag="lane table", width=170))
    return result("owner", q, summary, hits)


# ---------------------------------------------------------------- where

def resolve_tokens(d, words):
    """Exact lookups for single tokens of a multi-word query: unit id, atom or key, rule id, table."""
    out = []
    for tok in terms_of(words)[:8]:
        if FEATURE_TOKEN.match(tok):
            continue
        r = None
        if find_units(d, tok):
            r = cmd_unit(d, tok)
        elif "." in tok or tok.islower():
            a = cmd_atom(d, tok) if "." in tok else None
            if a and a["matched"]:
                r = a
            elif re.match(r"^[a-z][a-z0-9_]{3,}$", tok):
                t = cmd_table(d, tok)
                if any(h.get("tag") == "definition" for h in t["hits"]):
                    r = t
        if r is None and looks_like_rule(tok):
            c = cmd_rule(d, tok)
            if c["matched"] and any(h.get("tag") == "defines" for h in c["hits"]):
                r = c
        if r and r["matched"]:
            out.append((tok, r))
    return out


def cmd_where(d, words):
    if len(words) == 1:
        tok = words[0]
        for kind, fn in (("unit", lambda: cmd_unit(d, tok) if find_units(d, tok) else None),
                         ("atom", lambda: cmd_atom(d, tok)),
                         ("rule", lambda: cmd_rule(d, tok) if looks_like_rule(tok) else None),
                         ("table", lambda: cmd_table(d, tok) if re.match(r"^[a-z][a-z0-9_]*$", tok) else None)):
            r = fn()
            if r and r["matched"] and (kind != "table" or any(h.get("tag") in ("definition", "create") for h in r["hits"])):
                r["via"] = kind
                if kind in ("atom", "rule", "table"):
                    r["notes"].append("more: find.py grep %s" % tok)
                return r
    r = cmd_grep(d, words, cmd="where")
    r["via"] = "grep"
    for tok, tr in resolve_tokens(d, words)[:3]:
        r["notes"].append("exact %s %s: %s" % (tr["command"], tok, "; ".join(
            "%s:%d" % (h["file"], h["line"]) for h in tr["hits"][:3] if h.get("tag") != "pr-hint")))
    return r


# ---------------------------------------------------------------- output

def render(res, show_all=False, max_lines=DEFAULT_LINES):
    lines = list(res["summary"])
    for h in res["hits"]:
        tag = "[%s] " % h["tag"] if h.get("tag") else ""
        lines.append("%s%s:%d  § %s" % (tag, h["file"], h["line"], h["section"]))
        for e in h["excerpt"]:
            if e:
                lines.append("    " + e)
    lines += res["notes"]
    if res.get("via"):
        lines.insert(0, "(where -> %s)" % res["via"])
    if not show_all and len(lines) > max_lines:
        extra = len(lines) - max_lines + 1
        lines = lines[:max_lines - 1] + ["... %d more line(s); use --all" % extra]
    return "\n".join(lines)


def build_parser():
    p = argparse.ArgumentParser(prog="find.py", description="Deterministic docs finder (no LLM, no network).")
    p.add_argument("--root", default=ROOT, help="docs repo root (default: this checkout)")
    p.add_argument("--all", action="store_true", help="do not cap output at %d lines" % DEFAULT_LINES)
    p.add_argument("--json", action="store_true", help="machine-readable output")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, helptext in (("unit", "work-unit row, claim, docs and PR hints"), ("atom", "permission atom or entitlement key"),
                           ("rule", "rule/lock/decision id definition"), ("decision", "search decision files"),
                           ("table", "data-model table definition"), ("owner", "lane owner of a path or module"),
                           ("claim", "claim status of a unit"), ("grep", "ranked search across docs"),
                           ("where", "try unit, atom, rule, table, then ranked grep")):
        s = sub.add_parser(name, help=helptext)
        s.add_argument("query", nargs="+")
        if name in ("grep", "decision"):
            s.add_argument("--scope", choices=sorted(SCOPES) + ["all"], default=None)
    return p


def run(argv=None, out=None):
    a = build_parser().parse_args(argv)
    d = Docs(a.root)
    q = a.query
    if a.cmd == "unit":
        res = cmd_unit(d, q[0])
    elif a.cmd == "claim":
        res = cmd_claim(d, q[0])
    elif a.cmd == "atom":
        res = cmd_atom(d, q[0])
    elif a.cmd == "rule":
        res = cmd_rule(d, q[0])
    elif a.cmd == "table":
        res = cmd_table(d, q[0])
    elif a.cmd == "owner":
        res = cmd_owner(d, " ".join(q))
    elif a.cmd == "decision":
        res = cmd_decision(d, q, getattr(a, "scope", None))
    elif a.cmd == "grep":
        res = cmd_grep(d, q, getattr(a, "scope", None), limit=200 if a.all else 12)
    else:
        res = cmd_where(d, q)
    text = json.dumps(res, indent=1, sort_keys=True) if a.json else render(res, a.all)
    (out or sys.stdout).write(text + "\n")
    return 0 if res["matched"] else 1


if __name__ == "__main__":
    sys.exit(run())
