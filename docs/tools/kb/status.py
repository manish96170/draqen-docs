#!/usr/bin/env python3
"""Derive build status per work unit and per feature (KB-0). Standard library only.

A unit is `built` when any of these holds:
  1. its claim file (docs/build/claims/<unit>.md) has Status: merged;
  2. its work-units row text says `**MERGED`;
  3. a merged api PR title contains the unit id.
Other outcomes: `in_progress` (open claim, no build evidence), `not_confirmed`
(no evidence at all; NOT a claim that it is unbuilt) and `undecidable`
(conflicting or unreadable evidence; reported, never guessed).

Merged PR titles come from an offline snapshot (--prs-json, default
docs/tools/kb/merged-prs.json) or, with --gh, from `gh pr list`.
Overlay flags (counts never change): `partial` (built or in_progress unit that is only partly
implemented) and `blocked` (in_progress or not_confirmed unit waiting on something). They come from
claim lines `- partial: true`, `- partial_note: ...`, `- blocked_by: ...` and from the hand-maintained
docs/tools/kb/unit-flags.json ({unit id: {partial, partial_note, blocked_by}}).
Default writes docs/tools/kb/status.json; --check writes nothing and fails only on
undecidable units that are not in undecidable-baseline.txt.
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UNITS_CSV = os.path.join("docs", "tools", "work-units", "work-units.csv")
CLAIMS_DIR = os.path.join("docs", "build", "claims")
PRS_PATH = os.path.join(HERE, "merged-prs.json")
OUT_PATH = os.path.join(HERE, "status.json")
BASELINE_PATH = os.path.join(HERE, "undecidable-baseline.txt")
FLAGS_PATH = os.path.join(HERE, "unit-flags.json")
API_REPO = "manish96170/draqen-api"

OPEN_CLAIM = {"claimed", "in-review"}
BUILT_CLAIM = {"merged"}
SUSPECT_TITLE = re.compile(r"\b(revert|reverts|reverted|partial|partially|wip)\b|\bpart [0-9]+\b", re.I)
FIX_REF = re.compile(r"F[0-9]{2}[-:][A-Za-z0-9]+(?:-[A-Za-z0-9]+)*-fix\b", re.I)
PARTIAL_FIX = re.compile(r"\b(partial|partially|part of)\b|\brevert(s|ed)?\s+dotted\b", re.I)
FULL_REVERT = re.compile(r"\b(complete|completely|full|fully|whole|entire|entirely|all|of the unit)\b", re.I)
TOKEN = re.compile(r"F[0-9]{2}[-:][A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


def norm(token):
    return token.strip().upper().replace(":", "-")


def aliases(unit_id, feature):
    """All spellings of a unit id used in claims, PR titles and the table."""
    local = unit_id.split(":", 1)[1] if ":" in unit_id else unit_id
    out = {norm(unit_id)}
    out.add(norm("%s-%s" % (feature, local)))
    bare = re.sub(r"^U-", "", local, flags=re.I)
    for cand in (local, bare):
        if cand.upper().startswith(feature + "-"):
            out.add(norm(cand))
    return out


def load_units(root):
    units = []
    with open(os.path.join(root, UNITS_CSV), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            units.append(row)
    return units


def load_claims(root):
    claims = []
    d = os.path.join(root, CLAIMS_DIR)
    for name in sorted(os.listdir(d)):
        if not name.endswith(".md") or name == "README.md":
            continue
        unit = status = None
        flags = {}
        with open(os.path.join(d, name), encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^-?\s*(partial|partial_note|blocked_by):\s*(.+?)\s*$", line, re.I)
                if m:
                    key, val = m.group(1).lower(), m.group(2)
                    if key == "partial":
                        flags["partial"] = val.lower() in ("true", "yes")
                    else:
                        flags[key] = val
                    continue
                m = re.match(r"^- Unit:\s*(\S+)", line, re.I)
                if m and unit is None:
                    unit = m.group(1).rstrip(",;.")
                m = re.match(r"^- Status:\s*([A-Za-z-]+)", line, re.I)
                if m and status is None:
                    status = m.group(1).lower()
        claims.append({"file": name, "unit": unit or os.path.splitext(name)[0], "status": status, "flags": flags})
    return claims


def load_flags(path=FLAGS_PATH):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_prs(path=None, use_gh=False):
    if use_gh:
        out = subprocess.run(
            ["gh", "pr", "list", "-R", API_REPO, "--state", "merged", "--limit", "1000",
             "--json", "title,number"], check=True, capture_output=True, text=True).stdout
        prs = json.loads(out)
    else:
        with open(path or PRS_PATH, encoding="utf-8") as f:
            prs = json.load(f)
    return sorted(({"number": int(p["number"]), "title": p["title"]} for p in prs),
                  key=lambda p: p["number"])


def pr_refs(title):
    """Candidate unit tokens in a PR title (longest dash-prefix first per token)."""
    for m in TOKEN.finditer(title):
        parts = norm(m.group(0)).split("-")
        for n in range(len(parts), 1, -1):
            yield "-".join(parts[:n])


def compute(units, claims, prs, flag_map=None):
    alias_map = {}
    for u in units:
        for a in aliases(u["id"], u["feature"]):
            alias_map.setdefault(a, set()).add(u["id"])
    flag_map = flag_map or {}
    ev = {u["id"]: {"claim": [], "row": False, "prs": [], "suspect": [], "fix_suspect": [], "clean": [], "notes": []} for u in units}
    claims_without_unit = []
    claim_flags = {}
    for c in claims:
        hit = alias_map.get(norm(c["unit"]), set())
        if len(hit) != 1:
            claims_without_unit.append(c["file"])
            continue
        ev[next(iter(hit))]["claim"].append(c["status"])
        if c.get("flags"):
            claim_flags.setdefault(next(iter(hit)), {}).update(c["flags"])
    for u in units:
        if "**MERGED" in " ".join(v or "" for v in u.values()):
            ev[u["id"]]["row"] = True
    unknown_refs = set()
    for p in prs:
        seen = set()
        for tok in pr_refs(p["title"]):
            hit = alias_map.get(tok)
            if not hit:
                continue
            if len(hit) > 1:
                for uid in hit:
                    ev[uid]["notes"].append("ambiguous id %s in PR #%d" % (tok, p["number"]))
                seen.update(hit)
                continue
            uid = next(iter(hit))
            if uid in seen:
                continue
            seen.add(uid)
            ev[uid]["prs"].append(p["number"])
            if SUSPECT_TITLE.search(p["title"]):
                # scope: only titles matching SUSPECT_TITLE are judged here; -fix titles that do not match were never suspect (unchanged).
                # A matching -fix title that explicitly narrows its revert (partial / dotted) and never says full is tolerated when a clean PR exists
                narrow = (FIX_REF.search(p["title"]) and PARTIAL_FIX.search(p["title"])
                          and not FULL_REVERT.search(p["title"]))
                key = "fix_suspect" if narrow else "suspect"
                ev[uid][key].append(p["number"])
            elif not FIX_REF.search(p["title"]):
                ev[uid]["clean"].append(p["number"])
        for m in TOKEN.finditer(p["title"]):
            if not any(alias_map.get(t) for t in pr_refs(m.group(0))):
                unknown_refs.add(norm(m.group(0)))
    result = {}
    for u in units:
        e = ev[u["id"]]
        reasons = []
        claim_status = sorted(set(s or "none" for s in e["claim"]))
        for s in claim_status:
            if s not in OPEN_CLAIM | BUILT_CLAIM | {"released"}:
                reasons.append("unrecognised claim status %r" % s)
        positive = ("merged" in claim_status) or e["row"] or bool(e["prs"])
        # released = stale claim set free (owner answer B58-RELEASED): not evidence of a build
        suspect = list(e["suspect"])
        if not e["clean"] and not e["row"] and "merged" not in claim_status:
            suspect += e["fix_suspect"]
        if suspect:
            reasons.append("merged PR title says revert/partial: " + ", ".join("#%d" % n for n in sorted(suspect)))
        reasons.extend(e["notes"])
        if reasons:
            status = "undecidable"
        elif positive:
            status = "built"
        elif any(s in OPEN_CLAIM for s in claim_status):
            status = "in_progress"
        else:
            status = "not_confirmed"
        entry = {"feature": u["feature"], "status": status}
        evidence = []
        if "merged" in claim_status:
            evidence.append("claim:merged")
        if e["row"]:
            evidence.append("row:MERGED")
        evidence.extend("pr:#%d" % n for n in sorted(set(e["prs"])))
        if evidence:
            entry["evidence"] = evidence
        if status == "in_progress":
            entry["claim"] = claim_status
        if reasons:
            entry["reasons"] = sorted(reasons)
        result[u["id"]] = entry
    merged_flags = {}
    for src in (flag_map, claim_flags):
        for uid, fl in src.items():
            merged_flags.setdefault(uid, {}).update(fl)
    flag_problems = []
    for uid in sorted(merged_flags):
        fl = merged_flags[uid]
        if uid not in result:
            flag_problems.append("%s: unknown unit id" % uid)
            continue
        st = result[uid]["status"]
        flags = []
        if fl.get("partial"):
            if st in ("built", "in_progress"):
                flags.append("partial")
                if fl.get("partial_note"):
                    result[uid]["partial_note"] = fl["partial_note"]
            else:
                flag_problems.append("%s: partial needs built or in_progress, is %s" % (uid, st))
        if fl.get("blocked_by"):
            if st in ("in_progress", "not_confirmed"):
                flags.append("blocked")
                result[uid]["blocked_by"] = fl["blocked_by"]
            else:
                flag_problems.append("%s: blocked_by needs in_progress or not_confirmed, is %s" % (uid, st))
        if flags:
            result[uid]["flags"] = flags
    features = {}
    for uid, e in result.items():
        f = features.setdefault(e["feature"], {"units": 0, "built": 0, "in_progress": 0,
                                               "not_confirmed": 0, "undecidable": 0,
                                               "partial": 0, "blocked": 0})
        f["units"] += 1
        f[e["status"]] += 1
        for fl in e.get("flags", []):
            f[fl] += 1
    for f in features.values():
        if f["undecidable"]:
            f["status"] = "undecidable_units"
        elif f["built"] == f["units"]:
            f["status"] = "built"
        elif f["built"] or f["in_progress"]:
            f["status"] = "partly_built"
        else:
            f["status"] = "not_confirmed"
    return {
        "schema": 1,
        "units": result,
        "features": features,
        "undecidable": sorted(uid for uid, e in result.items() if e["status"] == "undecidable"),
        "claims_without_unit": sorted(claims_without_unit),
        "flag_problems": flag_problems,
        "pr_refs_not_in_table": sorted(unknown_refs),
    }


def dumps(data):
    return json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def load_baseline(path=BASELINE_PATH):
    out = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    out.add(line)
    return out


def main(argv=None, out=sys.stdout):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--prs-json", default=PRS_PATH, help="offline snapshot of merged api PR titles")
    ap.add_argument("--gh", action="store_true", help="read merged PRs through gh instead of the snapshot")
    ap.add_argument("--refresh-prs", action="store_true", help="with --gh: rewrite the snapshot file")
    ap.add_argument("--check", action="store_true", help="write nothing; fail on NEW undecidable units")
    ap.add_argument("--baseline", default=BASELINE_PATH)
    ap.add_argument("--output", default=OUT_PATH)
    ap.add_argument("--flags", default=FLAGS_PATH, help="hand-maintained unit flags json")
    ap.add_argument("--write-baseline", action="store_true")
    a = ap.parse_args(argv)

    prs = load_prs(a.prs_json, use_gh=a.gh)
    if a.gh and a.refresh_prs:
        with open(a.prs_json, "w", encoding="utf-8") as f:
            f.write(json.dumps(prs, indent=1, sort_keys=True) + "\n")
    data = compute(load_units(a.root), load_claims(a.root), prs, load_flags(a.flags))
    for prob in data["flag_problems"]:
        print("FLAG problem " + prob, file=out)
    if a.write_baseline:
        with open(a.baseline, "w", encoding="utf-8") as f:
            f.write("# Units whose status status.py cannot decide. --check fails only on units not listed here.\n")
            for uid in data["undecidable"]:
                f.write(uid + "\n")
    counts = {}
    for e in data["units"].values():
        counts[e["status"]] = counts.get(e["status"], 0) + 1
    print("units=%d %s" % (len(data["units"]), " ".join("%s=%d" % kv for kv in sorted(counts.items()))), file=out)
    if data["undecidable"]:
        print("undecidable: " + ", ".join(data["undecidable"]), file=out)
    if data["flag_problems"] and a.check:
        return 1
    if a.check:
        new = sorted(set(data["undecidable"]) - load_baseline(a.baseline))
        if new:
            for uid in new:
                print("NEW undecidable unit %s: %s" % (uid, "; ".join(data["units"][uid]["reasons"])), file=out)
            return 1
        return 0
    text = dumps(data)
    old = None
    if os.path.exists(a.output):
        with open(a.output, encoding="utf-8") as f:
            old = f.read()
    if old != text:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote " + os.path.relpath(a.output, a.root), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
