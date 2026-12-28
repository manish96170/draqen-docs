#!/usr/bin/env python3
"""Build docs/build/lanes/UI/MOCK-TO-REAL-TRACKER.md. Standard library only, deterministic, no network.

Reads origin/main (local refs, run `git fetch` in each repo first) of three sibling checkouts:
  mock-ui  src/pages/inventory.js, src/pages/aliases.js, <page dirs>, COMPONENTS.md
  api      contract/*.yaml (operation ids) and internal/gen/routes_gen.go (the mounted route table)
  ui       file tree (real UI evidence; rows are 'not started' unless overrides.json says otherwise)
Hand-maintained inputs next to this file: page-ops.json (page -> contract operations) and
overrides.json (real UI status, PR links, notes). Usage:
  python3 docs/tools/ui-tracker/gen.py --mock-ui PATH --api PATH --ui PATH [--check]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "build/lanes/UI/MOCK-TO-REAL-TRACKER.md"
SHOW = 6  # operation ids listed per state before "+N more"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def show(repo, path):
    return git(repo, "show", f"origin/main:{path}")


def parse_contract(api):
    """-> ops: list of (operation_id, path, file, designed)."""
    ops = []
    for name in sorted(git(api, "ls-tree", "--name-only", "origin/main", "contract/").split()):
        if not name.endswith(".yaml"):
            continue
        text = show(api, name)
        designed = bool(re.search(r"^x-draqen-stability:\s*[\"']?designed", text, re.M))
        path = None
        for line in text.splitlines():
            m = re.match(r"^  [\"']?(/[^\s\"']*)[\"']?:\s*$", line)
            if m:
                path = m.group(1)
                continue
            m = re.match(r"^\s+operationId:\s*(\S+)", line)
            if m and path:
                ops.append((m.group(1), path, name.split("/")[1], designed))
    return ops


def mounted_ids(api):
    return set(re.findall(r'OperationID: "([A-Za-z0-9_]+)"', show(api, "internal/gen/routes_gen.go")))


def op_state(op, mounted):
    if op[0] in mounted:
        return "mounted"
    return "designed" if op[3] else "merged"


def select(ops, specs):
    out = []
    for op in ops:
        for s in specs:
            if s.startswith("file:"):
                hit = op[2] == s[5:]
            elif s.startswith("="):
                hit = op[1] == s[1:]
            else:
                hit = op[1].startswith(s)
            if hit:
                out.append(op)
                break
    return out


def fmt_ids(ids):
    ids = sorted(ids)
    s = ", ".join(f"`{i}`" for i in ids[:SHOW])
    return s + (f", +{len(ids) - SHOW} more" if len(ids) > SHOW else "")


def ops_cell(specs, ops, mounted):
    """-> (cell text, summary kind, detail for next step)."""
    first = specs[0] if specs else ""
    if first.startswith("none:"):
        return "none (" + first[5:] + ")", "none", ""
    if first.startswith("missing:"):
        return "none in contract: " + first[8:], "missing", first[8:]
    sel = select(ops, specs)
    if not sel:
        return "no matching operations (check page-ops.json)", "missing", "no operations"
    by = {"mounted": [], "merged": [], "designed": []}
    for o in sel:
        by[op_state(o, mounted)].append(o[0])
    parts = []
    for k, label in (("mounted", "mounted"), ("merged", "merged, not mounted"), ("designed", "only designed")):
        if by[k]:
            parts.append(f"{label} ({len(by[k])}): {fmt_ids(by[k])}")
    kinds = {k for k, v in by.items() if v}
    files = sorted({o[2] for o in sel if op_state(o, mounted) != "mounted"})
    if kinds == {"mounted"}:
        return "<br>".join(parts), "all", ""
    kind = "some" if "mounted" in kinds else "none_mounted"
    return "<br>".join(parts), kind, ", ".join(files)


def parse_inventory(mock):
    text = show(mock, "src/pages/inventory.js")
    rows = []
    for m in re.finditer(r"^  \['([^']+)', '([^']+)', '([^']+)', '([^']+)'", text, re.M):
        rows.append(dict(id=m[1], route=m[2], title=m[3], area=m[4]))
    return rows


def parse_aliases(mock):
    text = show(mock, "src/pages/aliases.js")
    return dict(re.findall(r"^\s+'?([a-z-]+)'?: '([^']+)'", text, re.M))


def parse_components(mock):
    rows = []
    for line in show(mock, "COMPONENTS.md").splitlines():
        m = re.match(r"^\| ([A-Z][A-Za-z0-9]*) \| ([^|]*)\|", line)
        if m and m[1] != "Component":
            rows.append(m[1])
    return rows


def esc(s):
    return s.replace("|", "\\|")


def ui_status(entry):
    status = entry.get("status", "not started")
    pr = entry.get("pr")
    return f"{status} ({pr})" if pr else status


ARTEFACT_WAIT = "build now (generated client)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock-ui", required=True)
    ap.add_argument("--api", required=True)
    ap.add_argument("--ui", required=True)
    ap.add_argument("--check", action="store_true", help="exit 1 if the committed file differs")
    a = ap.parse_args()

    page_ops = json.loads((HERE / "page-ops.json").read_text())
    ov = json.loads((HERE / "overrides.json").read_text())
    ops = parse_contract(a.api)
    mounted = mounted_ids(a.api)
    pages = parse_inventory(a.mock_ui)
    aliases = parse_aliases(a.mock_ui)
    dirs = {l.split("/")[2] for l in git(a.mock_ui, "ls-tree", "-r", "--name-only", "origin/main", "src/pages").splitlines() if l.endswith("/page.jsx")}
    comps = parse_components(a.mock_ui)
    api_sha = git(a.api, "rev-parse", "--short=8", "origin/main").strip()
    mock_sha = git(a.mock_ui, "rev-parse", "--short=8", "origin/main").strip()
    ui_sha = git(a.ui, "rev-parse", "--short=8", "origin/main").strip()

    rows, counts, nexts = [], {}, {}
    for p in pages:
        e = ov.get("pages", {}).get(p["id"], {})
        specs = page_ops.get(p["id"])
        if specs is None:
            specs = ["missing:page not mapped in page-ops.json"]
        cell, kind, detail = ops_cell(specs, ops, mounted)
        if kind == "none":
            nxt = "build now"
        elif kind == "all":
            nxt = ARTEFACT_WAIT
        elif kind == "some":
            nxt = ARTEFACT_WAIT + "; the rest waits for the API (" + detail + ")"
        else:
            nxt = "wait for API: " + detail
        if e.get("next"):
            nxt = e["next"]
        if p["id"] in dirs:
            where = f"`src/pages/{p['id']}/`"
        elif p["id"] in aliases:
            where = f"`src/pages/inventory.js` (alias of `{aliases[p['id']]}`)"
        else:
            where = "`src/pages/inventory.js` (stub, no page yet)"
        note = f" {e['note']}" if e.get("note") else ""
        data = e.get("data", "mock")
        st = ui_status(e)
        counts[st.split(" (")[0]] = counts.get(st.split(" (")[0], 0) + 1
        nexts[nxt.split(" ")[0] + " " + nxt.split(" ")[1]] = nexts.get(nxt.split(" ")[0] + " " + nxt.split(" ")[1], 0) + 1
        rows.append(f"| page `{p['route']}` ({p['title']}), {where} | {esc(st)}{esc(note)} | {esc(cell)} | {data} | {esc(nxt)} |")
    ncomp = len(comps)
    for c in comps:
        e = ov.get("components", {}).get(c, {})
        st = ui_status(e)
        counts[st.split(" (")[0]] = counts.get(st.split(" (")[0], 0) + 1
        note = f" {e['note']}" if e.get("note") else ""
        nxt = e.get("next", "build now")
        rows.append(f"| component `{c}`, `src/ui-kit/{c}/` | {esc(st)}{esc(note)} | none (no API) | n/a | {nxt} |")

    n_mounted = len(mounted)
    prs = "".join(f"- {x}\n" for x in ov.get("merged_ui_prs", []))
    head = f"""# Mock-to-real tracker (generated)

Do not edit by hand: regenerate with `gen.py` (below). Mock `{mock_sha}`, api `{api_sha}`, ui `{ui_sha}` (origin/main of each when generated).

One row per mock page ({len(pages)}, from `src/pages/inventory.js`) and per mock ui-kit component ({ncomp}, from `COMPONENTS.md`). It replaces the one-time `GAP-LIST.md` (kept for the Dec 24 findings it records).

## How to update after each merged UI PR
1. Edit `docs/tools/ui-tracker/overrides.json`: under `pages.<page-id>` or `components.<Name>` set `status` (`in progress` or `done`), `pr` (e.g. `ui#40`), optional `note`, `data` (`real API` once it reads the API) and `next`. PRs that match no row (platform and sync work) go in `merged_ui_prs`.
2. After each merged api PR that mounts operations, nothing to edit: the operation states come from the api contract and route table. A new mock page needs one line in `page-ops.json`.
3. Run `git fetch` in the mock-ui, api and ui checkouts, then `python3 docs/tools/ui-tracker/gen.py --mock-ui <path> --api <path> --ui <path>` and commit the regenerated file.

## Legend
- Operation states: mounted = in the api route table (`internal/gen/routes_gen.go`, served by the server); merged, not mounted = in a contract file without the `designed` marker but not in the route table; only designed = contract file is marked `x-draqen-stability: designed` (no handler yet). The api route table has {n_mounted} mounted operations.
- Real UI status comes from the draqen-ui main branch. A page whose operations are mounted reads "build now (generated client)": no hand-written clients; use the RTK Query client generated per API tag under `src/platform/api/generated` (gen:api, pinned contract version, drift check; ui#57).

## Merged UI PRs not tied to a row
{prs or '- none recorded'}
## Totals
Rows by real UI status: {', '.join(f'{k}: {v}' for k, v in sorted(counts.items()))}. Pages by next step: {', '.join(f'{k}: {v}' for k, v in sorted(nexts.items()))}. Components: {ncomp}, all build now unless overridden.

| Mock name + location | Real UI status | Contract operations needed | Data today | Next step |
|---|---|---|---|---|
"""
    text = head + "\n".join(rows) + "\n"
    if a.check:
        if not OUT.exists() or OUT.read_text() != text:
            print("tracker is stale: rerun gen.py", file=sys.stderr)
            sys.exit(1)
        return
    OUT.write_text(text)
    print(f"wrote {OUT.name}: {len(pages)} pages, {ncomp} components; status {counts}; next {nexts}")


if __name__ == "__main__":
    main()
