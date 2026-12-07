#!/usr/bin/env python3
"""Build the global Draqen build plan from the work-unit tables of features/F00..F28.

Usage: python3 tools/work-units/build.py   (run from anywhere; paths are relative to docs/)
Outputs: tools/work-units/work-units.json, work-units.csv and 19-build-order.md.
Python 3 stdlib only. Never edits the F docs.
"""
import csv
import fnmatch
import heapq
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.abspath(os.path.join(HERE, "..", ".."))
FEATURES = os.path.join(DOCS, "features")
OUT_JSON = os.path.join(HERE, "work-units.json")
OUT_CSV = os.path.join(HERE, "work-units.csv")
OUT_MD = os.path.join(DOCS, "19-build-order.md")

DAYS = {"S": 0.5, "M": 1.0, "L": 2.0}
# Slice order per feature (R2-X5): a unit may depend only on units of the same or an earlier slice.
# F04: core < ff. F19: a and c are both P1 (rank together), b (OAuth, P2) after. F28: a < b < c.
SLICE_RANK = {
    "F04": {"core": 1, "ff": 2},
    "F19": {"a": 1, "c": 1, "b": 2},
    "F28": {"a": 1, "b": 2, "c": 3},
    "F05": {"a": 1, "b": 1},
    "F17": {"a": 1, "b": 1, "c": 2},
    "F21": {"a": 1, "b": 1, "c": 1},
}
# Units tagged "after" (any feature) and the listed (feature, slice) pairs are sequenced after the first release:
# they stay in the doc table (so their edges are checked) but are not counted in the build plan.
AFTER_SLICE = "after"
AFTER_FEATURE_SLICES = {("F17", "c"), ("F26", "c")}
AFTER_UNITS = []
# One-line allow-list of slice exceptions: (unit id, dependency id) -> reason.
SLICE_ALLOW = {}
DEFERRED_DOCS = {"F30"}  # after the first release: table kept in the doc, not counted
# Proposal documents of batch 50 (Dec 7 2026): their unit tables are PROPOSALS for the owner (review/stage1/COUNT-CHANGE-PROPOSAL-B50.md)
# and must not change the counted plan until the owner confirms the figures. Remove a file name from this set when its units are confirmed.
PROPOSAL_DOC_FILES = {
    "F05b-time-capture-l2.md", "F07b-view-facets-panel.md", "F07c-filter-keys-and-quick-filters.md", "F08b-display-options-additions.md",
    "F08c-insights-additions.md", "F09b-internal-requests.md", "F31-ai-filter.md", "F32-timesheets-l3.md", "F33-cost-billing-l4.md",
    "F34-resource-planning-l5.md",
}
SPIKE_DAYS = 6.0  # F12-U00 timebox (F12 section 10.1)
OVERSIZE_PATHS = 15
SESSIONS = [5, 10, 20, 40, 80]

# Legacy foundation names used inside the F docs: F1 repo/CI, F2 contract kit,
# F3 core backend kit, F4 UI kit.
LEGACY_UNIT = {"F2": ("F00", 4), "F3": ("F00", 0)}
LEGACY_FEATURE = {"F1": "F27", "F4": "F26"}

INDOC_WORDS = {"mock", "mocks", "stub", "stubs", "contract", "handlers", "draft", "or", "and", "api", "units", "ok"}
EXTERNAL_WORDS = None  # any other following word makes a bare number a data-model reference


# ---------------------------------------------------------------- parsing helpers
def split_row(line):
    """Split a markdown table row on pipes outside backticks and not escaped."""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    cells, cur, tick = [], [], False
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "`":
            tick = not tick
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            cur.append("|")
            i += 2
            continue
        if ch == "|" and not tick:
            cells.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur).strip())
    return cells


def find_table(lines):
    """Return (header_cells, rows) for the work-unit table of one doc."""
    start = None
    for i, l in enumerate(lines):
        if re.match(r"^##\s+\d+\.\s+.*work units", l, re.I):
            start = i
            break
    if start is None:
        return None, []
    for i in range(start, len(lines)):
        if re.match(r"^\|\s*ID\s*\|", lines[i], re.I):
            header = split_row(lines[i])
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append((j + 1, lines[j]))
                j += 1
            return header, rows
    return None, []


def brace_expand(s):
    m = re.search(r"\{([^{}]*)\}", s)
    if not m:
        return [s]
    out = []
    for alt in m.group(1).split(","):
        out.extend(brace_expand(s[: m.start()] + alt.strip() + s[m.end():]))
    return out


def extract_paths(cell, feat):
    """Exact path patterns from a 'files' cell. Bare filenames inherit the previous dir."""
    raw = re.findall(r"`([^`]*)`", cell)
    if not raw:
        raw = []
    toks = []
    for r in raw:
        buf, depth, cur = [], 0, ""
        for ch in r:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            if (ch in ", ;" or ch.isspace()) and depth == 0:
                if cur:
                    toks.append(cur)
                cur = ""
            else:
                cur += ch
        if cur:
            toks.append(cur)
    paths, prev_dir = [], None
    for t in toks:
        t = t.strip().rstrip(".,;")
        if t in ("...", "…", "+") or not t:
            continue
        if not ("/" in t or re.search(r"\.[A-Za-z0-9]+$", t) or "*" in t):
            continue
        if t.startswith("(") or re.match(r"https?:", t) or t.startswith("--"):
            continue
        for p in brace_expand(t):
            if "/" in p:
                prev_dir = p.rsplit("/", 1)[0]
            elif prev_dir is not None:
                p = prev_dir + "/" + p
            else:
                p = "[%s]/%s" % (feat, p)
            if not p.startswith("[") and p.split("/")[0] not in KNOWN_ROOTS and not p.startswith("*"):
                p = "{%s}/%s" % (feat, p)
            paths.append(p)
    seen, out = set(), []
    for p in paths:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


KNOWN_ROOTS = {"internal", "cmd", "tools", "db", "contract", "src", "deploy", "testdata", "docs", "mocks", "schemas",
               "migrations", "config", "workers", "infra", "tests", "test", "sdk", "sdks", "packages", "scripts", "web",
               "pkg", "api", ".github", "floci", "cdk", "lambda", "lambdas", "ui", "e2e", "bench", "fixtures", "cli",
               "mcp", "docker", "build", "ci", "openapi", "spec", "specs", "go", "ts", "py", "python", "js", "perf"}


def unit_number(uid):
    m = re.search(r"(\d+)$", uid)
    return int(m.group(1)) if m else None


def parse_docs():
    docs = {}
    problems = []
    for fn in sorted(os.listdir(FEATURES)):
        m = re.match(r"^(F\d\d)[a-z]?-.*\.md$", fn)
        if not m or fn.endswith("-mock-coverage.md") or fn in PROPOSAL_DOC_FILES:
            continue
        feat = m.group(1)
        if feat in DEFERRED_DOCS:
            continue
        with open(os.path.join(FEATURES, fn), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        header, rows = find_table(lines)
        slice_idx = None
        if header is not None:
            names = [h.strip().lower() for h in header]
            slice_idx = names.index("slice") if "slice" in names else None
        if header is None:
            problems.append({"kind": "no_table", "feature": feat, "msg": "work-unit table not found in %s" % fn})
            continue
        units = []
        for ln, row in rows:
            c = split_row(row)
            slice_tag = ""
            if slice_idx is not None and len(c) > slice_idx:
                slice_tag = c.pop(slice_idx).strip().lower()
            if len(c) < 7:
                problems.append({"kind": "bad_row", "feature": feat, "msg": "%s line %d: %d columns" % (fn, ln, len(c))})
                continue
            if len(c) > 8:  # stray pipes: fold surplus into acceptance, keep last two as size/parallel
                c = c[:5] + [" | ".join(c[5:-2]), c[-2], c[-1]]
            if len(c) == 7:
                c.append("")
            uid, title, side, files, deps, acc, size, par = c[:8]
            uid = uid.strip("` ")
            if slice_tag == AFTER_SLICE or (feat, slice_tag) in AFTER_FEATURE_SLICES:
                AFTER_UNITS.append({"id": "%s:%s" % (feat, uid), "size": size.strip().upper(), "slice": slice_tag})
                continue
            units.append({
                "id": "%s:%s" % (feat, uid), "feature": feat, "local_id": uid, "num": unit_number(uid),
                "title": title, "side": side.strip().lower(), "files_raw": files, "paths": extract_paths(files, feat),
                "deps_raw": deps, "acceptance": acc, "size": size.strip().upper(), "parallel_with": par,
                "source": "features/%s:%d" % (fn, ln), "slice": slice_tag,
            })
        docs.setdefault(feat, []).extend(units)  # F06b-*.md adds to the units of F06 (split files share one feature)
    return docs, problems


# ---------------------------------------------------------------- dependency resolution
UNIT_RE = re.compile(
    r"(?<![\w`.\-/])(?:(?P<f>F\d\d)[-:])?(?P<p>U-F\d\d-|U-|KB-|[UI](?=\d))?(?P<n>\d+)"
    r"(?:\s*(?:\.\.|-|\u2013)\s*(?:(?:F\d\d[-:])?(?:U-F\d\d-|U-|KB-|[UI])?)(?P<m>\d+))?"
    r"(?P<s>(?:/\d+)*)"
)
FEAT_RE = re.compile(r"(?<![\w-])(F\d\d)(?![-:\w])|(?<![\w-])(F[1-4])(?![-:\w\d])")


def build_index(docs):
    by_num = {}
    for feat, units in docs.items():
        d = defaultdict(list)
        for u in units:
            d[u["num"]].append(u)
        by_num[feat] = d
    return by_num


def feature_roots(docs, feat):
    roots = []
    for u in docs.get(feat, []):
        if u.get("_hard_local_free") and not is_spike(u) and not re.search(r"fixture|seed|mock", u["title"], re.I):
            roots.append(u)
    return roots or [u for u in docs.get(feat, []) if u.get("_hard_local_free")]


def hint_match(docs, feat, hints):
    """Find the unit in feat whose title/files mention an explicit hint."""
    for h in hints:
        key = re.sub(r"^[\w]+\.", "", h).strip("`").lower()  # 'rules.Managed' -> 'managed'
        if len(key) < 4:
            continue
        found = [u for u in docs.get(feat, []) if key in (u["title"] + " " + u["files_raw"]).lower()]
        if len(found) == 1:
            return found[0]
    return None


def resolve_deps(docs):
    by_num = build_index(docs)
    problems = []
    for feat, units in docs.items():
        for idx, u in enumerate(units):
            u["deps"] = []        # hard unit ids
            u["soft_deps"] = []   # (feature, reason) not resolved to a unit
            u["external"] = []    # data-model / prose references (informational)
            u["unresolved"] = []  # unresolved unit refs
            text = u["deps_raw"]
            hints = re.findall(r"`([^`]*)`", text)
            t = re.sub(r"`[^`]*`", "\u00a7", text)
            low = t.lower().strip()
            if low in ("", "none", "-", "\u2014", "n/a") or low.startswith("none ("):
                continue
            if re.match(r"^(all|most)\b", low) or low.startswith("ui units") or low.startswith("ui + api"):
                prior = units[:idx]
                if "api" in low or "rest" in low:
                    prior = [x for x in prior if x["side"] == "api"]
                elif low.startswith("ui"):
                    prior = [x for x in prior if x["side"] == "ui" or x["side"] == "api"]
                u["deps"] = [x["id"] for x in prior]
                u["aggregate"] = True
                continue
            if re.match(r"^(this doc|section|contract$|crypto$)", low):
                u["external"].append(text)
                continue

            def add_unit_ref(feat_t, n, lo_hi=None):
                tgt = by_num.get(feat_t)
                if tgt is None:
                    u["unresolved"].append("%s (feature %s has no table)" % (n, feat_t))
                    return
                nums = [n] if lo_hi is None else range(lo_hi[0], lo_hi[1] + 1)
                got = False
                for k in nums:
                    for x in tgt.get(k, []):
                        if x["id"] != u["id"]:
                            u["deps"].append(x["id"])
                            got = True
                if not got:
                    u["unresolved"].append("%s:%s" % (feat_t, n if lo_hi is None else "%d..%d" % lo_hi))

            consumed = []
            ext_ctx_end = -1
            for m in UNIT_RE.finditer(t):
                s, e = m.span()
                f, p, n, mm, sl = m.group("f"), m.group("p"), int(m.group("n")), m.group("m"), m.group("s")
                tail = t[e:]
                prev = t[s - 1] if s > 0 else ""
                bare = f is None and p is None
                if bare:
                    before = t[:s].rstrip()
                    if ext_ctx_end >= 0 and re.fullmatch(r"\s*[,;]\s*", t[ext_ctx_end:s]):
                        u["external"].append(m.group(0))
                        ext_ctx_end = e
                        continue
                    if before and before[-1] not in ",;+/(" and not before.endswith(" and"):
                        u["external"].append(m.group(0))
                        ext_ctx_end = e
                        continue
                    nxt = re.match(r"\s+([A-Za-z\u00a7(]+|\d+)", tail)
                    if prev == "(":
                        u["external"].append(m.group(0))
                        continue
                    if tail.startswith("\u00a7") or (nxt and nxt.group(1).lower() not in INDOC_WORDS):
                        if nxt and nxt.group(1).lower() in ("migrations", "migration", "mig", "tables", "table") or (nxt and nxt.group(1).isdigit()):
                            ext_ctx_end = e + (nxt.end() if nxt else 0)
                        u["external"].append(m.group(0).strip() + (" " + hints[0] if tail.startswith("\u00a7") and hints else ""))
                        continue
                    if n not in by_num.get(feat, {}) and not mm:
                        u["external"].append(m.group(0))
                        continue
                target = f or feat
                if f is not None and target != feat and f not in docs:
                    u["unresolved"].append(m.group(0))
                    continue
                if mm:
                    lo, hi = sorted((n, int(mm)))
                    add_unit_ref(target, n, (lo, hi))
                else:
                    add_unit_ref(target, n)
                for x in re.findall(r"/(\d+)", sl or ""):
                    add_unit_ref(target, int(x))
                consumed.append((s, e))

            masked = list(t)
            for s, e in consumed:
                for k in range(s, e):
                    masked[k] = " "
            t2 = "".join(masked)
            for m in FEAT_RE.finditer(t2):
                tok = m.group(1) or m.group(2)
                if tok in LEGACY_UNIT:
                    ft, nn = LEGACY_UNIT[tok]
                    for x in by_num[ft].get(nn, []):
                        if x["id"] != u["id"]:
                            u["deps"].append(x["id"])
                    continue
                ft = LEGACY_FEATURE.get(tok, tok)
                if ft == feat:
                    continue
                if ft not in docs:
                    u["unresolved"].append(tok)
                    continue
                hit = hint_match(docs, ft, hints)
                if hit:
                    u["deps"].append(hit["id"])
                else:
                    u["soft_deps"].append(ft)
            u["deps"] = sorted(set(u["deps"]), key=lambda x: (x.split(":")[0], unit_number(x.split(":")[1]) or 0))
            u["soft_deps"] = sorted(set(u["soft_deps"]))
    return problems


# ---------------------------------------------------------------- graph
def find_cycles(nodes, edges):
    """Tarjan SCC; returns SCCs with size > 1 or self loops."""
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]
    sys.setrecursionlimit(100000)

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in edges.get(v, ()):
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1 or v in edges.get(v, ()):
                out.append(sorted(comp))

    for v in nodes:
        if v not in index:
            strong(v)
    return out


def reaches(edges_rev, start, goal):
    """True if goal is reachable from start following edges_rev (dep -> dependents)."""
    seen, st = set(), [start]
    while st:
        v = st.pop()
        if v == goal:
            return True
        if v in seen:
            continue
        seen.add(v)
        st.extend(edges_rev.get(v, ()))
    return False


def build_graph(docs, units_by_id):
    """deps[v] = set of prerequisites actually used for scheduling (hard + safe soft)."""
    deps = {uid: set() for uid in units_by_id}
    dependents = defaultdict(set)
    dropped = []
    for u in units_by_id.values():
        for d in u["deps"]:
            if d in units_by_id and d != u["id"]:
                deps[u["id"]].add(d)
    # Baseline (18-parallel-build-plan Wave 0): nothing starts before F00:U00 interfaces are frozen.
    if "F00:U00" in units_by_id:
        for v, u in units_by_id.items():
            if v != "F00:U00" and not is_spike(u):
                deps[v].add("F00:U00")
    cycles = find_cycles(list(units_by_id), deps)
    cyc_nodes = {n for c in cycles for n in c}
    # break hard cycles for scheduling: drop edges that stay inside an SCC, highest-numbered first
    for c in cycles:
        cs = set(c)
        for n in c:
            for d in sorted(deps[n]):
                if d in cs and units_by_id[d]["num"] is not None and units_by_id[n]["num"] is not None \
                        and (units_by_id[d]["feature"], units_by_id[d]["num"]) >= (units_by_id[n]["feature"], units_by_id[n]["num"]):
                    deps[n].discard(d)
                    dropped.append((n, d))
    for v, ds in deps.items():
        for d in ds:
            dependents[d].add(v)
    for feat, us in docs.items():
        for u in us:
            u["_hard_local_free"] = not any(units_by_id[d]["feature"] == feat for d in deps[u["id"]]) and not u.get("aggregate")
    soft_added, soft_skipped = [], []
    for u in sorted(units_by_id.values(), key=lambda x: (x["feature"], x["num"] or 0)):
        for ft in u["soft_deps"]:
            for r in feature_roots(docs, ft):
                if r["id"] == u["id"] or r["id"] in deps[u["id"]]:
                    continue
                if reaches(dependents, u["id"], r["id"]):  # r already depends on u -> would cycle
                    soft_skipped.append((u["id"], r["id"]))
                    continue
                deps[u["id"]].add(r["id"])
                dependents[r["id"]].add(u["id"])
                soft_added.append((u["id"], r["id"]))
    return deps, dependents, cycles, dropped, soft_added, soft_skipped


def topo_levels(deps, dependents, units_by_id, done=frozenset()):
    indeg = {v: len([d for d in ds if d not in done]) for v, ds in deps.items() if v not in done}
    level = {}
    cur = [v for v, n in indeg.items() if n == 0]
    lv = 0
    while cur:
        nxt = []
        for v in cur:
            level[v] = lv
        for v in cur:
            for w in dependents.get(v, ()):
                if w in indeg:
                    indeg[w] -= 1
                    if indeg[w] == 0:
                        nxt.append(w)
        cur = nxt
        lv += 1
    return level


def is_spike(u):
    return bool(re.search(r"wave 0.*spike|^spike", u["title"], re.I))


def dur(u):
    if is_spike(u):
        return SPIKE_DAYS
    return DAYS.get(u["size"], 1.0)


def critical_path(deps, units_by_id, order):
    best = {}
    prev = {}
    for v in order:
        b, p = 0.0, None
        for d in deps[v]:
            if best[d] > b:
                b, p = best[d], d
        best[v] = b + dur(units_by_id[v])
        prev[v] = p
    end = max(best, key=lambda k: best[k])
    path = []
    while end:
        path.append(end)
        end = prev[end]
    return list(reversed(path)), max(best.values()), best


def simulate(n, deps, dependents, units_by_id, tail):
    """List scheduling on n sessions, priority = longest remaining path (critical-path first)."""
    indeg = {v: len(ds) for v, ds in deps.items()}
    ready = [(-tail[v], v) for v, k in indeg.items() if k == 0]
    heapq.heapify(ready)
    running = []  # (finish, v)
    t, finished = 0.0, 0
    total = len(deps)
    util = 0.0
    while finished < total:
        while ready and len(running) < n:
            _, v = heapq.heappop(ready)
            d = dur(units_by_id[v])
            util += d
            heapq.heappush(running, (t + d, v))
        t, v = heapq.heappop(running)
        done = [v]
        while running and running[0][0] <= t + 1e-9:
            done.append(heapq.heappop(running)[1])
        for v in done:
            finished += 1
            for w in dependents.get(v, ()):
                indeg[w] -= 1
                if indeg[w] == 0:
                    heapq.heappush(ready, (-tail[w], w))
    return t, util / (t * n) if t else 0


# ---------------------------------------------------------------- validation
def file_conflicts(units):
    """Two units (any feature) owning the same path or overlapping glob patterns."""
    owners = defaultdict(set)
    for u in units:
        for p in u["paths"]:
            owners[p].add(u["id"])
    conflicts = []
    exact = {p: sorted(o) for p, o in owners.items() if len(o) > 1}
    for p, o in exact.items():
        conflicts.append({"path": p, "units": o, "kind": "exact"})
    globs = [p for p in owners if "*" in p]
    others = list(owners)
    seen = set()
    for g in globs:
        for p in others:
            if p == g:
                continue
            if fnmatch.fnmatchcase(p, g) or ("*" in p and fnmatch.fnmatchcase(g, p)):
                us = sorted(owners[g] | owners[p])
                if len(us) > 1 and not (owners[g] == owners[p] and len(owners[g]) == 1):
                    key = tuple(sorted((g, p)))
                    if key in seen:
                        continue
                    seen.add(key)
                    conflicts.append({"path": "%s  ~  %s" % (g, p), "units": us, "kind": "glob-overlap"})
    return conflicts


def propose_owner(units_by_id, uids, level, kind_hint=""):
    """Earliest level, then smallest feature/number: the unit that creates the file first."""
    def key(x):
        u = units_by_id[x]
        return (level.get(x, 999), u["feature"], u["num"] or 0)
    return sorted(uids, key=key)[0]


def validate(docs, units_by_id, deps, cycles, level):
    problems = []
    for u in units_by_id.values():
        acc = re.sub(r"[\s`]", "", u["acceptance"]).lower()
        if len(acc) < 8 or acc in ("-", "none", "tbd", "todo"):
            problems.append({"kind": "missing_acceptance", "unit": u["id"], "msg": "acceptance criteria empty or too short: %r" % u["acceptance"]})
        if not u["paths"]:
            problems.append({"kind": "missing_paths", "unit": u["id"], "msg": "no exact file path found in %r" % u["files_raw"][:100]})
        elif all(p.startswith("[") for p in u["paths"]):
            problems.append({"kind": "relative_paths_only", "unit": u["id"], "msg": "only bare filenames, no directory: %s" % ", ".join(u["paths"][:3])})
        if u["size"] not in DAYS:
            problems.append({"kind": "bad_size", "unit": u["id"], "msg": "size %r is not S/M/L" % u["size"]})
        elif u["size"] == "L" and len(u["paths"]) > OVERSIZE_PATHS:
            problems.append({"kind": "oversized", "unit": u["id"], "msg": "L unit owns %d paths (> %d); split" % (len(u["paths"]), OVERSIZE_PATHS)})
        elif u["size"] != "L" and len(u["paths"]) > OVERSIZE_PATHS:
            problems.append({"kind": "oversized", "unit": u["id"], "msg": "%s unit owns %d paths (> %d)" % (u["size"], len(u["paths"]), OVERSIZE_PATHS)})
        for r in u["unresolved"]:
            problems.append({"kind": "unresolved_dep", "unit": u["id"], "msg": "unit reference not found: %s (raw: %s)" % (r, u["deps_raw"][:80])})
    for c in cycles:
        problems.append({"kind": "cycle", "unit": c[0], "msg": "dependency cycle: " + " <-> ".join(c)})
    for u in units_by_id.values():
        rank = SLICE_RANK.get(u["feature"])
        if rank is None:
            continue
        if u.get("slice") not in rank:
            problems.append({"kind": "slice_missing", "unit": u["id"], "msg": "slice tag %r is not one of %s" % (u.get("slice"), sorted(rank))})
            continue
        for dep in sorted(deps.get(u["id"], ())):
            v = units_by_id.get(dep)
            if v is None or v["feature"] != u["feature"] or v.get("slice") not in rank:
                continue
            if rank[v["slice"]] > rank[u["slice"]] and (u["id"], dep) not in SLICE_ALLOW:
                problems.append({"kind": "slice_violation", "unit": u["id"], "msg": "%s (slice %s) depends on %s (slice %s)" % (u["id"], u["slice"], dep, v["slice"])})
    return problems


# ---------------------------------------------------------------- report
def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") for x in r) + " |")
    return "\n".join(out)


def main():
    docs, problems = parse_docs()
    resolve_deps(docs)
    units = [u for f in sorted(docs) for u in docs[f]]
    units_by_id = {u["id"]: u for u in units}
    dup = [k for k in {u["id"] for u in units} if sum(1 for x in units if x["id"] == k) > 1]
    for d in dup:
        problems.append({"kind": "duplicate_id", "unit": d, "msg": "unit id appears twice"})

    deps, dependents, cycles, dropped, soft_added, soft_skipped = build_graph(docs, units_by_id)
    level_all = topo_levels(deps, dependents, units_by_id)
    spike_ids = {u["id"] for u in units if is_spike(u)}
    level = topo_levels(deps, dependents, units_by_id, done=frozenset(spike_ids))
    for s in spike_ids:
        level[s] = -1
    order = sorted(deps, key=lambda v: level_all.get(v, 0))
    path, cp_days, best = critical_path(deps, units_by_id, order)
    tail = {}
    for v in reversed(order):
        tail[v] = dur(units_by_id[v]) + max((tail[w] for w in dependents.get(v, ()) if w in tail), default=0)

    problems += validate(docs, units_by_id, deps, cycles, level)
    conflicts = file_conflicts(units)
    for c in conflicts:
        c["proposed_owner"] = propose_owner(units_by_id, c["units"], level_all)
        problems.append({"kind": "file_conflict", "unit": c["units"][0], "msg": "%s owned by %s" % (c["path"], ", ".join(c["units"]))})

    for u in units:
        u["deps_resolved"] = sorted(deps[u["id"]])
        u["level"] = level_all.get(u["id"])
        u["level_after_spikes"] = level.get(u["id"])
        u["duration_days"] = dur(u)
        u["earliest_finish_days"] = best.get(u["id"])
        u["on_critical_path"] = u["id"] in path
        for k in [k for k in u if k.startswith("_")]:
            del u[k]

    sims = {}
    for n in SESSIONS:
        t, util = simulate(n, deps, dependents, units_by_id, tail)
        sims[n] = (t, util)

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump({"units": units, "problems": problems, "file_conflicts": conflicts,
                   "critical_path": path, "critical_path_days": cp_days,
                   "simulation_days": {str(n): sims[n][0] for n in sims}}, fh, indent=1)
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "feature", "slice", "title", "side", "size", "days", "level", "deps", "soft_feature_deps", "paths", "acceptance", "source"])
        for u in units:
            w.writerow([u["id"], u["feature"], u.get("slice", ""), u["title"], u["side"], u["size"], u["duration_days"], u["level"],
                        " ".join(u["deps_resolved"]), " ".join(u["soft_deps"]), " ".join(u["paths"]), u["acceptance"], u["source"]])

    write_report(docs, units, units_by_id, deps, level_all, level, path, cp_days, best, sims, conflicts, problems,
                 cycles, dropped, soft_added, soft_skipped, spike_ids, dependents)
    kinds = defaultdict(int)
    for p in problems:
        kinds[p["kind"]] += 1
    print("units=%d problems=%d %s" % (len(units), len(problems), dict(kinds)))
    print("session_days=%.1f" % sum(dur(u) for u in units))
    print("after_first_release_units=%d (%.1f session-days, not counted)" % (len(AFTER_UNITS), sum(DAYS.get(a["size"], 0) for a in AFTER_UNITS)))
    print("critical_path=%.1f days (%d units)" % (cp_days, len(path)))
    for n in SESSIONS:
        print("N=%d -> %.1f days (util %.0f%%)" % (n, sims[n][0], sims[n][1] * 100))


def write_report(docs, units, U, deps, level_all, level, path, cp_days, best, sims, conflicts, problems,
                 cycles, dropped, soft_added, soft_skipped, spike_ids, dependents):
    L = []
    w = L.append
    total_days = sum(dur(u) for u in units)
    w("# 19. Global build order (generated)")
    w("")
    w("Generated by `tools/work-units/build.py` from section 10 (work units) of `features/F00..F30`. Do not edit by hand; "
      "re-run the script. Machine-readable copies: `tools/work-units/work-units.json`, `tools/work-units/work-units.csv`.")
    w("")
    w("Unit ids are namespaced `F<NN>:<ID>` (for example `F00:U03`, `F06:F06-12`). Size to days: S = 0.5, M = 1, L = 2 session-days "
      "(the Wave 0 spike `F12:F12-U00` uses its 6-day timebox). Total effort: **%.1f session-days** over **%d units**." % (total_days, len(units)))
    w("")
    w("## 1. Parsing and resolution rules (assumptions)")
    w("")
    w("- Dependencies that name a unit (`U05`, `F02-03`, `KB-04..06`, `F00:U03`, `U-F10-04`, ranges, `a/b` lists) are hard edges. `all`, `all API units`, `UI units` mean every earlier row of that doc (matching side).")
    w("- Bare two-digit numbers followed by a word (`01 tables`, `02 migrations`, `06 jobs`) or a backticked name are references to the data-model docs (`data-model/01..06`) or to other features' interfaces without a unit id. They are not scheduled edges; they are listed in section 9 only when they name a feature (`F12 \\`filterast\\``).")
    w("- Legacy foundation names: `F3` (core backend kit) resolves to `F00:U00` (frozen interfaces), `F2` (contract kit) to `F00:U04`, `F4` (UI kit) to the roots of F26, `F1` (repo/CI) to the roots of F27.")
    w("- Baseline: every unit (except `F00:U00` and spikes) depends on `F00:U00`, per `18-parallel-build-plan.md` (\"nothing else starts until the core interfaces are frozen\").")
    w("- A feature reference without a unit (for example `F20`, `F12 \\`filterast\\``) maps to a unit only when the backticked hint matches exactly one unit title/path in the target feature. Otherwise it is reported as unresolved (section 9) and, so the schedule is not optimistic, treated as a soft edge to the target feature's root units (no in-doc deps, excluding fixtures/mocks). A soft edge that would create a cycle is skipped.")
    w("- `Wave 0 spikes` = units whose title contains `spike` (`F12:F12-U00`). Day-one lists treat them as done.")
    w("")

    w("## 2. Totals")
    w("")
    feats = sorted(docs)
    rows = []
    for f in feats:
        us = docs[f]
        rows.append([f, len(us)] + [sum(1 for u in us if u["size"] == s) for s in "SML"] +
                    [sum(1 for u in us if u["side"] == sd) for sd in ("api", "ui", "infra")] + ["%.1f" % sum(dur(u) for u in us)])
    rows.append(["**Total**", len(units)] + [sum(1 for u in units if u["size"] == s) for s in "SML"] +
                [sum(1 for u in units if u["side"] == sd) for sd in ("api", "ui", "infra")] + ["%.1f" % total_days])
    w(table(["Feature", "Units", "S", "M", "L", "api", "ui", "infra", "Session-days"], rows))
    other = sorted({u["side"] for u in units} - {"api", "ui", "infra"})
    if other:
        w("")
        w("Other side values found: " + ", ".join(other))
    w("")

    w("## 3. Topological levels (max useful parallel sessions per level)")
    w("")
    w("Level = longest chain of prerequisites (0 = no prerequisites). Units READY at level N can all run at the same time once level N-1 units are merged, so the count is the maximum useful parallelism if the schedule were strictly level-by-level. Real schedules start units as soon as their own prerequisites finish, so the simulation in section 6 is the better estimate.")
    w("")
    by_level = defaultdict(list)
    for u in units:
        by_level[level_all[u["id"]]].append(u)
    rows = []
    cum = 0
    for lv in sorted(by_level):
        us = by_level[lv]
        cum += len(us)
        fc = defaultdict(int)
        for u in us:
            fc[u["feature"]] += 1
        top = ", ".join("%s:%d" % (k, v) for k, v in sorted(fc.items(), key=lambda kv: -kv[1])[:6])
        rows.append([lv, len(us), cum, "%.1f" % sum(dur(u) for u in us), top])
    w(table(["Level", "Units READY", "Cumulative", "Session-days at level", "Largest features"], rows))
    w("")
    wid = max(len(v) for v in by_level.values())
    w("Maximum width: **%d** units (level %d). Depth: **%d** levels." % (wid, max(by_level, key=lambda k: len(by_level[k])), len(by_level)))
    w("")

    w("## 4. Day-one units (after Wave 0 spikes)")
    w("")
    w("Wave 0 spikes treated as done: " + (", ".join("`%s`" % x for x in sorted(spike_ids)) or "none") + ".")
    w("")
    day0 = [u for u in units if level.get(u["id"]) == 0]
    day1 = [u for u in units if level.get(u["id"]) == 1]
    free = [u for u in units if not u["deps"] and not u["soft_deps"] and not is_spike(u)]
    w("Step A: **%d unit(s)** have no prerequisite once the spikes are done: %s. Everything else waits for the frozen interfaces (baseline edge, section 1)." % (len(day0), ", ".join("`%s`" % x["id"] for x in day0)))
    w("")
    w("Step B: **%d units** are ready as soon as `F00:U00` is merged (about day 1 after the spike decision). This is the day-one parallel width." % len(day1))
    w("")
    rows = []
    for u in sorted(day1, key=lambda x: (x["feature"], x["num"] or 0)):
        rows.append([u["id"], u["title"][:55], u["side"], u["size"], ", ".join("`%s`" % p for p in u["paths"][:4]) + (" ... (+%d)" % (len(u["paths"]) - 4) if len(u["paths"]) > 4 else "")])
    w(table(["Unit", "Title", "Side", "Size", "Files"], rows))
    w("")
    w("Without the baseline edge, %d units name no prerequisite at all (parse-level roots). Their docs assume the platform kit exists." % len(free))
    w("")

    w("## 5. Critical path")
    w("")
    w("Longest chain by estimated duration: **%.1f session-days**, **%d units**. No amount of parallelism finishes the build faster than this." % (cp_days, len(path)))
    w("")
    rows = []
    acc = 0.0
    for i, v in enumerate(path, 1):
        acc += dur(U[v])
        rows.append([i, v, U[v]["title"][:60], U[v]["size"], dur(U[v]), "%.1f" % acc])
    w(table(["#", "Unit", "Title", "Size", "Days", "Cumulative days"], rows))
    w("")
    near = sorted([u for u in units if not u["on_critical_path"] if False], key=lambda x: 0)
    w("")

    w("## 6. Calendar estimate by session count")
    w("")
    w("List scheduling: a unit starts when all prerequisites are merged and a session is free; ready units are picked longest-remaining-chain first. Assumes zero merge/review latency and perfect session availability, so treat as a lower bound; plan 20-40% extra for review, conflicts and rework. Working days, one session-day = one session working one day.")
    w("")
    rows = []
    for n in SESSIONS:
        t, util = sims[n]
        rows.append([n, "%.1f" % t, "%.1f weeks" % (t / 5), "%.0f%%" % (util * 100), "%.1fx" % (t / cp_days)])
    w(table(["Sessions", "Working days", "Calendar (5-day weeks)", "Session utilisation", "vs critical path"], rows))
    w("")
    w("Critical-path floor: %.1f days. Total effort: %.1f session-days (so 1 session needs at least %.1f days)." % (cp_days, total_days, total_days))
    w("")

    w("## 7. File-ownership conflicts")
    w("")
    ex = [c for c in conflicts if c["kind"] == "exact"]
    gl = [c for c in conflicts if c["kind"] != "exact"]
    w("%d exact-path conflicts and %d glob-overlap conflicts (two units listing the same file, or one unit's glob covering another's file). Proposed owner = the unit that is earliest in the dependency order (creates the file first); the other units must treat the file as read-only and request edits through the owner, or the doc table must be corrected." % (len(ex), len(gl)))
    w("")
    if ex:
        w("### Exact")
        w("")
        rows = [[("`%s`" % c["path"]), ", ".join(c["units"]), c["proposed_owner"]] for c in sorted(ex, key=lambda c: c["path"])]
        w(table(["Path", "Units", "Proposed owner"], rows))
        w("")
    if gl:
        grp = defaultdict(lambda: [set(), 0])
        for c in gl:
            g = c["path"].split("  ~  ")[0]
            grp[g][0].update(c["units"])
            grp[g][1] += 1
        w("### Glob overlap (grouped by glob; N = overlapped files or patterns)")
        w("")
        rows = [["`%s`" % g, n, ", ".join(sorted(us)), propose_owner(U, us, level_all)] for g, (us, n) in sorted(grp.items())]
        w(table(["Glob", "N", "Units", "Proposed owner"], rows))
        w("")

    w("## 8. Units lacking acceptance criteria, paths or sized wrongly")
    w("")
    for kind, label in (("missing_acceptance", "Missing acceptance criteria"), ("missing_paths", "No exact file path"),
                        ("relative_paths_only", "Only bare filenames (directory not stated)"),
                        ("bad_size", "Bad size value"), ("oversized", "Oversized (more than %d paths)" % OVERSIZE_PATHS)):
        ps = [p for p in problems if p["kind"] == kind]
        w("### %s (%d)" % (label, len(ps)))
        w("")
        if ps:
            for p in ps:
                w("- `%s`: %s" % (p["unit"], p["msg"]))
        else:
            w("None.")
        w("")

    w("## 9. Dependency resolution problems")
    w("")
    ur = [p for p in problems if p["kind"] == "unresolved_dep"]
    w("### Unresolved unit references (%d)" % len(ur))
    w("")
    for p in ur or []:
        w("- `%s`: %s" % (p["unit"], p["msg"]))
    if not ur:
        w("None.")
    w("")
    soft = [(u["id"], u["soft_deps"], u["deps_raw"]) for u in units if u["soft_deps"]]
    w("### Feature-level references with no named unit (%d units)" % len(soft))
    w("")
    w("These cite a feature or its interface without a unit id and could not be mapped to a single unit. Scheduled as soft edges to the target feature's root units. Fix by naming the unit in the F doc.")
    w("")
    for uid, fs, raw in soft:
        w("- `%s` -> %s (raw: `%s`)" % (uid, ", ".join(fs), raw[:90].replace("`", "'")))
    w("")
    w("Soft edges added: %d; skipped because they would create a cycle: %d." % (len(soft_added), len(soft_skipped)))
    w("")
    if soft_skipped:
        for a, b in soft_skipped:
            w("- skipped soft edge `%s` -> `%s` (mutual feature references)" % (a, b))
        w("")
    w("### Cycles (%d)" % len(cycles))
    w("")
    for c in cycles:
        w("- " + " <-> ".join("`%s`" % x for x in c))
    if not cycles:
        w("None among hard edges.")
    else:
        w("")
        w("Back-edges dropped for scheduling: " + ", ".join("`%s` -> `%s`" % (a, b) for a, b in dropped))
    w("")
    other = [p for p in problems if p["kind"] in ("no_table", "bad_row", "duplicate_id")]
    if other:
        w("### Parse problems")
        w("")
        for p in other:
            w("- %s: %s" % (p["kind"], p["msg"]))
        w("")

    w("## 10. Recommended session-launch schedule")
    w("")
    sched, t = schedule_events(units, deps, dependents, U, level_all, 40)
    w("Derived from the 40-session simulation (section 6): sessions launched per working-day band, with the units that start in that band. Launch more sessions only while the ready queue is longer than the idle sessions; otherwise the extra sessions idle.")
    w("")
    rows = []
    for band, (starts, running) in sched:
        fcount = defaultdict(int)
        for v in starts:
            fcount[U[v]["feature"]] += 1
        rows.append([band, len(starts), running, ", ".join("%s:%d" % (k, c) for k, c in sorted(fcount.items(), key=lambda kv: -kv[1])[:8])])
    w(table(["Days", "Units started", "Peak sessions busy", "Starts by feature (top 8)"], rows))
    w("")
    w("Suggested waves:")
    w("")
    w("1. **Wave 0 (days 0-6):** spike `F12:F12-U00` (1-2 sessions) in parallel with `F00:U00` (1 session); hold every `Y`-marked collab unit until the spike report decides Yjs vs lock.")
    w("2. **Wave 1 (after `F00:U00` merges, ~day 1):** launch up to the day-one width (%d units, section 4) in one batch; this is the first big fan-out (platform kit units plus every feature's migrations/contract/fixtures roots). Cap by review capacity." % len(day1))
    w("3. **Wave 2 (platform kit complete):** F01/F02/F03 identity, members, workspace and F04 issues core; they unlock everything else, so give them the first sessions and review capacity.")
    w("4. **Wave 3:** domain streams (F05-F11, F13-F18) in parallel, UI units on mocks as soon as each feature's fixtures/contract unit lands.")
    w("5. **Wave 4:** integration-heavy features (F19-F23, F25, F28), then hardening: all `all`-dependent units (E2E, perf, security) run last.")
    w("")
    w("## 11. Risk notes")
    w("")
    w("- **Single choke point:** `F00:U00` blocks every other unit (baseline edge); its interfaces must be frozen and reviewed before anything else starts. Any later signature change fans out to all dependent units.")
    w("- **Critical path is dominated by the platform kit and identity/issues chain** (see section 5); a slip there moves the whole date, whereas slack exists in UI-on-mocks units.")
    w("- **Collab spike (F12):** 6-day timebox; units marked `Y` cannot start until the decision. If the lock fallback wins, F12 scope and its dependents change.")
    w("- **Estimates are optimistic:** zero merge latency, no rework, sizes taken at face value. Size legends differ between docs (for example F06 defines L as 3-4 days; F00 as <= 2 days); the plan uses S/M/L = 0.5/1/2 for all. Recompute with `L = 3.5` if F06's legend is the norm.")
    w("- **File conflicts** (section 7) cause merge conflicts as soon as two sessions run in parallel; resolve ownership before launching Wave 1.")
    w("- **Soft feature edges** (section 9) are inferred; if the real dependency is lighter, the schedule is pessimistic, if heavier, optimistic.")
    w("- **Aggregate units** (`all`, `UI units`) are scheduled last in their feature and will form a long tail; their prerequisites are every earlier row, which may over-serialise.")
    w("- **Review capacity** (not modelled): at 40+ sessions the merge queue and integrator session become the bottleneck (see `18-parallel-build-plan.md` throttle signals).")
    w("")
    w("## 12. Validation summary")
    w("")
    kinds = defaultdict(int)
    for p in problems:
        kinds[p["kind"]] += 1
    w(table(["Problem kind", "Count"], sorted(kinds.items())))
    w("")
    w("Total validation problems: **%d**." % len(problems))
    w("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))


def schedule_events(units, deps, dependents, U, level, n):
    tail = {}
    order = sorted(deps, key=lambda v: level[v])
    for v in reversed(order):
        tail[v] = dur(U[v]) + max((tail[x] for x in dependents.get(v, ()) if x in tail), default=0)
    indeg = {v: len(d) for v, d in deps.items()}
    ready = [(-tail[v], v) for v, k in indeg.items() if k == 0]
    heapq.heapify(ready)
    running, t = [], 0.0
    log = []  # (t, v)
    peak = []
    fin = 0
    while fin < len(deps):
        while ready and len(running) < n:
            _, v = heapq.heappop(ready)
            heapq.heappush(running, (t + dur(U[v]), v))
            log.append((t, v))
            peak.append((t, len(running)))
        t, v = heapq.heappop(running)
        done = [v]
        while running and running[0][0] <= t + 1e-9:
            done.append(heapq.heappop(running)[1])
        for v in done:
            fin += 1
            for x in dependents.get(v, ()):
                indeg[x] -= 1
                if indeg[x] == 0:
                    heapq.heappush(ready, (-tail[x], x))
    bands, edges = [], [0, 1, 3, 6, 10, 15, 20, 30, 40, 60, 90, 120, 10 ** 6]
    for a, b in zip(edges, edges[1:]):
        starts = [v for (s, v) in log if a <= s < b]
        pk = max([p for (s, p) in peak if a <= s < b], default=0)
        if starts:
            bands.append(("%d-%s" % (a, "end" if b == 10 ** 6 else b), (starts, pk)))
    return bands, t


if __name__ == "__main__":
    main()
