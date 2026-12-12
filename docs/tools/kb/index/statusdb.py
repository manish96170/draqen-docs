"""Store status.json (units, features) and the merged PR titles in the index, so the MCP server can answer
status questions with evidence from the index alone. Missing inputs give empty tables."""
import json
import os

STATUS_REL = os.path.join("docs", "tools", "kb", "status.json")
PRS_REL = os.path.join("docs", "tools", "kb", "merged-prs.json")


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write(db, docs_root):
    sj = _load(os.path.join(docs_root, STATUS_REL))
    sj = sj if isinstance(sj, dict) else {}
    prs = _load(os.path.join(docs_root, PRS_REL))
    units = sj.get("units") if isinstance(sj.get("units"), dict) else {}
    feats = sj.get("features") if isinstance(sj.get("features"), dict) else {}
    db.executemany("INSERT INTO unit_status VALUES (?,?,?,?)", [
        (u, str(v.get("feature", "")), str(v.get("status", "not_confirmed")), json.dumps(v, sort_keys=True))
        for u, v in sorted(units.items())])
    db.executemany("INSERT INTO feature_status VALUES (?,?,?)", [
        (f, str(v.get("status", "")), json.dumps(v, sort_keys=True)) for f, v in sorted(feats.items())])
    rows = {}
    for p in prs if isinstance(prs, list) else []:
        if isinstance(p, dict) and isinstance(p.get("number"), int):
            rows[p["number"]] = str(p.get("title", ""))
    db.executemany("INSERT INTO merged_prs VALUES (?,?)", sorted(rows.items()))
