#!/usr/bin/env python3
"""Regenerate the unit-based parts of docs/build/SKIP-LIST.md and docs/build/SEQUENCE.md.

Sources (nothing is typed in twice):
  * features/F*.md unit tables (via build.py's parser): slice tags `after` and F17/F26 slice `c`, plus the whole
    F30 table and F21-U35/U36 (not parsed by build.py).
  * tools/work-units/work-units.json: counted units, levels, critical path.
  * docs/spikes/reports/*.md: a spike counts as run only if its report file exists.

Only the text between the GENERATED markers is rewritten. Everything outside the markers is maintained by hand.
Run from anywhere:  python3 tools/work-units/skiplist.py          (rewrite)
                    python3 tools/work-units/skiplist.py --check  (exit 1 if the files are stale)
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import build  # noqa: E402

DOCS = build.DOCS
FEATURES = build.FEATURES
SKIP_MD = os.path.join(DOCS, "build", "SKIP-LIST.md")
SEQ_MD = os.path.join(DOCS, "build", "SEQUENCE.md")
REPORTS = os.path.join(DOCS, "spikes", "reports")
BEGIN = "<!-- BEGIN GENERATED: %s (python3 tools/work-units/skiplist.py) -->"
END = "<!-- END GENERATED: %s -->"
DAYS = build.DAYS

# why / entry criteria / gate per skip group. Every skipped unit must map to one group (checked below).
GROUPS = {
    "F05-later": ("F05 later units (canned and translate hooks, inline anchored comments)",
                  "R3B-C2 and R3B-O2 (batch 20): first release keeps F05 slices a and b; these two are fast-follow.",
                  "F05-U19, U04, U18 merged; flags `comments.allow_translate`, `canned`, `issue_detail.inline_comments` stay default off.",
                  "owner schedule only; no spike"),
    "F17c": ("F17 slice c and F26 slice c (strict data rules, browser store keys, encrypted store)",
             "R3B-C1 (batch 20), D-BDB-8 (no encryption by default; `security.strict_data_rules` is an Enterprise add-on).",
             "F17-U15 and F26-U10, U20, U39 merged; spike S13 run; strict numbers D-BDB-17 (approved Nov 21) used as the test targets.",
             "spike S13 (brief only, not run); D-BDB-8, D-BDB-17"),
    "F21-later": ("F21 later adapters, two-way sync flag and compat exports",
                  "R3B-C3 (batch 20): Jira Server/DC, Jira XML, GitHub adapters, Linear and Jira compat CSV and the two-way sync rollout flag are after the first release.",
                  "F21 slices a to c merged (U12, U13, U16, U18, U21, U24); egress rules RULE-58 reused; two-way flag on for our workspace only.",
                  "owner schedule only; no spike"),
    "F30-linked": ("F21 units that follow F30 (external ids, stub-search wizard step)",
                   "Batch 17 D1: F30 is after the first release; these two units only make sense with F30-U16 and U17.",
                   "F30 entry criteria closed (F30 section 1.5) and F30-U16, U17 merged.",
                   "same gate as F30 (spike S12, counsel review)"),
    "parity-later": ("Settings parity units (custom emojis, Google Sheets, AI and agents, Loops, MCP connectors, agent personalization)",
                     "Proposals awaiting owner (batch 26, `review/linear-settings-parity.md` autopilot picks 2 and 3): none of these is in the first release.",
                     "Phase 4 entry for AI and Loops (`04-phases.md`); entitlements `ai`, `ai_byo_key`, `loops` and every flag default off; F18-19 and F28-U26 merged; owner confirms the picks.",
                     "owner confirmation of batch 26 picks; no spike"),
    "tiers-later": ("Admin tier deferrals (cross-company mode, access reviews, operator tier; batch 27)",
                    "Owner decision Nov 24 (`review/hierarchy-and-admin-tiers.md` B3): defer the cross-company mode, the operator tier and access reviews until the first MSP customer, a hosted operator organisation or a compliance ask.",
                    "First MSP customer or compliance request; F02-13 and F02-18 merged; the deferred tables (`organizations`, `organization_grants`, `access_reviews`, `instance_operator_scopes`) are expand-only migrations.",
                    "owner schedule only; no spike"),
    "b27-later": ("Batch 27 observed-feature units (Pulse, release pipelines, team permission defaults)",
                  "Proposals awaiting owner (batch 27): Linear features seen in the settings observation, off by default behind entitlements; not in the first release.",
                  "Owner confirms the picks; entitlements `release_pipelines`, `team_permission_defaults` and flag `pulse.enabled` default off; F17-U11, F11-14, F03-09 merged.",
                  "owner confirmation of batch 27 picks; no spike"),
    "menu-later": ("Issue menu pass units after the first release (view insights, convert to project, coding tools; batch 33)",
                   "Proposals awaiting owner (batch 33, W1B7-I1, W1B7-C1, W1B7-O1): the first-release menu, folders, drafts and reminders ship counted; insights (Plus), Convert to > Project and the Open in coding tools list are later.",
                   "Owner confirms the batch 33 picks; entitlement `view_insights` and flags `features.issueInsights`, `issues.convert_project.enabled` default off; F08-U19 and F07-U14 merged; F10-U04 merged.",
                   "owner confirmation of batch 33 picks; no spike"),
    "initiative-later": ("Initiative parity after the first release: lead team, private initiatives, undo of a resolve, label groups, initiative ids and resources (Dec 3 2026)",
                         "Owner-approved Dec 3 2026 (W1B7-O7): status, priority, labels and saved views of initiatives are in the first release; lead team and private initiatives follow it because they need visibility and security tests (owner-approved in principle, W1B7-O8). Undo of a resolve, label groups, initiative ids `I-n` and initiative resources are REQUIRED parity items scheduled after the first release; their timing and shape are proposals awaiting owner (W1B7-O9, W1B7-P7).",
                         "U-F10-36, U-F10-48, U-F10-49 and U-F10-38 merged and released; the visibility function of F10 section 6 reused; owner confirms the lead team and `team` visibility shape (F10 RULE-78).",
                         "owner confirmation of the shape; no spike"),
    "initiative-attach-later": ("Issue labels attached to an initiative, delete with Convert to a label, computed Initiative filter, Promote to initiative (batch 38, Dec 3 2026)",
                                "Owner wishes of Dec 3 2026, all adopted by the owner the same day (batch 39: the table `initiative_issue_labels`, the computed rollup, the timing after the first release, the conversion subset, the limits; ADR-015 13.10). Not a Linear parity feature (verified in Linear's public GraphQL schema), so it follows the first release.",
                                "U-F10-36, U-F10-49, U-F10-53, U-F10-38 and U-F10-39 merged and released; F07-U04 and F08-U19 merged; F00-U14 queue available; the owner adoption is recorded (batch 39); the table is already counted (380 tables in the data model, 5.18).",
                                "a measurement of the rollup at 100,000 issues (proposal: p95 under 300 ms) before any cache"),
    "post-launch-later": ("Post-launch units named after the first release (GCP Pub/Sub queue, OCI Queue, Splunk HEC and syslog sinks, issues fast-follow contract tests; Dec 5 2026)",
                          "Owner decision Dec 5 2026 (B10, accepting the recommended answers): F27-I55 and F27-I57 (F27 section 11 lists them as post-launch), F22-U-34 (F22 section 1: built right after launch, flag off at launch) and F04-U39 (second pass of U19 for the fast-follow operations) are not in the counted first release.",
                          "First release shipped; F27-I54 and I56 merged (I55, I57), F22-U-8 merged (U-34), F04-U19, U15, U16, U37 and U38 merged (U39); I57 keeps its decision gate on the OCI Queue service limits.",
                          "owner schedule only; no spike"),
    "F30": ("F30 archive tiering (18 units, table kept in the doc, not counted)",
            "Batch 17 D1 (after the first release); R3B-A1 measure first; R3B-R1 bounded copies; R3B-A2 auto-unarchive.",
            "F30 section 1.5: spike S12 run with bytes per table on a 100k-issue seed, at least 80 percent of bytes in the heavy history tables (proposal), counsel sign-off on the 30 and 35 day numbers, D-F30-6 confirmed, plan gate error 402 or 422 answered (X5), `tiered` tombstone reason, single `Problem` schema.",
            "spike S12 (brief only, not run); counsel review; X5"),
}

# Units that each spike or decision gates. Ranges are expanded; ids are checked against work-units.json.
def rng(feat, prefix, a, b, width=2):
    return ["%s:%s%0*d" % (feat, prefix, width, i) for i in range(a, b + 1)]


SPIKE_GATES = [
    ("S4 Lambda cold start + DB modes", "S4",
     ["F00:U05", "F00:U55", "F27:I02", "F27:I05", "F27:I06", "F27:I13", "F27:I70", "F27:I71", "F27:I72"],
     "AWS sandbox (us-east-2) and the Neon key; Neon is the default database, so the Neon arm decides the defaults"),
    ("S6 Hybrid push", "S6",
     ["F17:F17-U32", "F17:F17-U33", "F26:F26-U14", "F27:I15", "F27:I35"],
     "AWS sandbox; push is off by default, so only the push half waits"),
    ("S9 Tier move by logical replication", "S9",
     rng("F00", "U", 43, 54) + rng("F25", "U", 45, 55),
     "Docker Postgres locally, RDS pair in the AWS sandbox; Neon optional"),
    ("S10 Fair queueing", "S10", None,
     "Docker or Floci locally, SQS and Lambda in the AWS sandbox"),
    ("S8 re-run (restrictive RLS cost, H14 Neon parity)", "S8",
     ["F00:U10", "F00:U11", "F00:U12", "F04:F04-U05", "F26:F26-U13"],
     "Neon key for H14; report exists (GO-WITH-CHANGES), the re-run list is the open part"),
    ("S2 / S2b real-AWS confirmation", "S2",
     ["F12:F12-U00", "F12:F12-U17", "F27:I15"],
     "AWS sandbox; collab is off by default, lock mode is the default path"),
    ("S13 AES-GCM segment overhead", "S13",
     ["F17:F17-U42", "F17:F17-U43", "F17:F17-U44", "F17:F17-U45", "F26:F26-U48", "F26:F26-U49", "F26:F26-U50", "F26:F26-U51"],
     "browsers only (Chromium, Firefox, WebKit); no AWS"),
    ("S12 Archive restore latency", "S12", "F30", "S3 or object store measurement; counsel review is a separate gate"),
    ("S11 Fleet + PoolSet, schemas per database", "S11", [],
     "brief not written; gates selling the schema tier or any silo (D-MC-12, D-MC-16), no work-unit id"),
]
STATE_NAMES = {"S2": ["S2-report.md", "S2b-report.md"]}
AWS_PENDING = {"S4", "S6", "S9", "S10"}


def load_units():
    with open(os.path.join(HERE, "work-units.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    return data, {u["id"]: u for u in data["units"]}


def parse_skipped():
    """All units outside the counted first release, with title, size and source line."""
    out = []
    for fn in sorted(os.listdir(FEATURES)):
        m = re.match(r"^(F\d\d)[a-z]?-.*\.md$", fn)
        if not m or fn.endswith("-mock-coverage.md"):
            continue
        feat = m.group(1)
        with open(os.path.join(FEATURES, fn), encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        header, rows = build.find_table(lines)
        if header is None:
            continue
        names = [h.strip().lower() for h in header]
        sidx = names.index("slice") if "slice" in names else None
        for ln, row in rows:
            c = build.split_row(row)
            tag = ""
            if sidx is not None and len(c) > sidx:
                tag = c.pop(sidx).strip().lower()
            if len(c) < 7:
                continue
            uid, title, size, deps = c[0].strip("` "), c[1], c[-2].strip().upper(), c[4]
            if feat == "F30" or tag == build.AFTER_SLICE or (feat, tag) in build.AFTER_FEATURE_SLICES:
                out.append({"id": "%s:%s" % (feat, uid), "feature": feat, "local": uid, "title": title, "size": size,
                            "slice": tag or "-", "deps": deps, "source": "features/%s:%d" % (fn, ln)})
    # F21-U35, U36: prose table after F30, parsed by nothing
    fn = "F21-import-sync-export.md"
    with open(os.path.join(FEATURES, fn), encoding="utf-8") as fh:
        for ln, line in enumerate(fh.read().split("\n"), 1):
            m = re.match(r"^\| (F21-U3[56]) \| (.*?) \| (api|ui) \| .*\| ([SML]) \| [^|]*\|?\s*$", line)
            if m:
                c = build.split_row(line)
                out.append({"id": "F21:" + m.group(1), "feature": "F21", "local": m.group(1), "title": c[1], "size": c[-2].strip().upper(),
                            "slice": "after", "deps": c[4], "source": "features/%s:%d" % (fn, ln)})
    return out


PARITY_LATER = {"F05:F05-U33", "F05:F05-U34", "F05:F05-U35", "F21:F21-U41", "F21:F21-U42", "F21:F21-U43", "F26:F26-U55",
                "F28:F28-U48", "F28:F28-U49", "F28:F28-U50"} | {"F18:F18-%d" % n for n in range(30, 37)}


TIERS_LATER = {"F02:F02-19", "F02:F02-22", "F02:F02-39", "F02:F02-40", "F02:F02-41", "F02:F02-42", "F02:F02-43",
               "F02:F02-44", "F02:F02-45", "F02:F02-47", "F10:U-F10-31", "F10:U-F10-32", "F10:U-F10-33", "F25:U50"}
B27_LATER = {"F03:F03-36", "F11:F11-32", "F11:F11-33", "F17:F17-U46", "F17:F17-U47"}


INITIATIVE_LATER = {"F10:U-F10-%d" % n for n in list(range(64, 69)) + list(range(72, 81))}


INITIATIVE_ATTACH_LATER = {"F10:U-F10-%d" % n for n in range(81, 92)}


POST_LAUNCH_LATER = {"F27:I55", "F27:I57", "F22:U-34", "F04:F04-U39"}


MENU_LATER = {"F08:F08-U42", "F08:F08-U43", "F07:F07-U34", "F10:U-F10-45", "F10:U-F10-46", "F26:F26-U58"}


def group_of(u):
    if u["id"] in POST_LAUNCH_LATER:
        return "post-launch-later"
    if u["id"] in MENU_LATER:
        return "menu-later"
    if u["id"] in INITIATIVE_ATTACH_LATER:
        return "initiative-attach-later"
    if u["id"] in INITIATIVE_LATER:
        return "initiative-later"
    if u["id"] in TIERS_LATER:
        return "tiers-later"
    if u["id"] in B27_LATER:
        return "b27-later"
    if u["id"] in PARITY_LATER:
        return "parity-later"
    if u["feature"] == "F30":
        return "F30"
    if u["local"] in ("F21-U35", "F21-U36"):
        return "F30-linked"
    return {"F05": "F05-later", "F17": "F17c", "F26": "F17c", "F21": "F21-later"}.get(u["feature"])


def dependents(skipped, counted):
    """Counted units whose dependency text names a skipped unit (the check that nothing counted needs it)."""
    ids = {s["id"]: s for s in skipped}
    found = defaultdict(list)
    for u in counted.values():
        text = u["deps_raw"] or ""
        for sid, s in ids.items():
            if s["feature"] == "F30" and False:
                continue
            full = re.search(r"(?<![\w-])%s(?!\d)" % re.escape(s["local"]), text)
            short = None
            if u["feature"] == s["feature"]:
                n = re.search(r"(\d+)$", s["local"]).group(1)
                short = re.search(r"(?<![\w-])U-?0*%d(?!\d)" % int(n), text)
            if full or short:
                found[sid].append(u["id"])
    return found


def fmt_days(x):
    return ("%.1f" % x)


def esc(t):
    return t.replace("|", "\\|").replace("\n", " ")


def gen_skip(data, counted):
    skipped = parse_skipped()
    if len(skipped) != len({s["id"] for s in skipped}):
        raise SystemExit("duplicate skipped ids")
    # cross-check with build.py
    build.AFTER_UNITS.clear()
    build.parse_docs()
    after_build = {a["id"] for a in build.AFTER_UNITS}
    mine = {s["id"] for s in skipped if s["feature"] != "F30" and s["local"] not in ("F21-U35", "F21-U36")}
    if after_build != mine:
        raise SystemExit("skipped-unit mismatch with build.py: %s" % sorted(after_build ^ mine))
    for s in skipped:
        if group_of(s) not in GROUPS:
            raise SystemExit("no skip group for %s" % s["id"])
        if s["id"] in counted:
            raise SystemExit("%s is both skipped and counted" % s["id"])
    dep = dependents(skipped, counted)
    by_group = defaultdict(list)
    for s in skipped:
        by_group[group_of(s)].append(s)
    L = []
    tot_days = sum(DAYS.get(s["size"], 0) for s in skipped)
    sizes = Counter(s["size"] for s in skipped)
    L.append("Generated from the unit tables of `features/F*.md` (slice tag `after`, F17 and F26 slice `c`, the whole F30 table, F21-U35 and U36) and cross-checked against `build.py` (%d `after` units, %.1f days) and the counted table (`work-units.json`, %d units)." % (
        len(after_build), sum(DAYS.get(a["size"], 0) for a in build.AFTER_UNITS), len(counted)))
    L.append("")
    L.append("**%d units, %.1f session-days not counted** (S/M/L = %d/%d/%d). Counted units that name any of them in their dependency text: **%s**." % (
        len(skipped), tot_days, sizes["S"], sizes["M"], sizes["L"], ("%d (see the Unblocks column)" % sum(1 for v in dep.values() if v)) if dep else "none"))
    L.append("")
    L.append("| Group | Units | Days | Why skipped | Entry criteria | Gated by |")
    L.append("|---|---|---|---|---|---|")
    for g, (name, why, entry, gate) in GROUPS.items():
        us = by_group.get(g, [])
        L.append("| %s | %d | %s | %s | %s | %s |" % (esc(name), len(us), fmt_days(sum(DAYS.get(u["size"], 0) for u in us)), esc(why), esc(entry), esc(gate)))
    L.append("")
    for g, (name, *_rest) in GROUPS.items():
        us = by_group.get(g, [])
        if not us:
            continue
        L.append("**%s**" % name)
        L.append("")
        L.append("| ID | Name | Size | Slice | Depends on (doc text) | Counted units naming it | Source |")
        L.append("|---|---|---|---|---|---|---|")
        for u in us:
            L.append("| %s | %s | %s | %s | %s | %s | %s |" % (u["id"], esc(u["title"]), u["size"], u["slice"], esc(u["deps"]) or "-",
                                                            ", ".join(dep.get(u["id"], [])) or "none", u["source"]))
        L.append("")
    return "\n".join(L), skipped


def report_state(key, names=None):
    names = names or ["%s-report.md" % key]
    have = [n for n in names if os.path.exists(os.path.join(REPORTS, n))]
    return have, names


def gen_external(data, counted, skipped):
    skipped_ids = {s["id"] for s in skipped}
    L = []
    L.append("Spike gates come from `spikes/README.md` (Dependencies table). A spike counts as **run** only when its report file exists in `spikes/reports/`; state below is read from the file system. Unit ids are checked against the work-unit data.")
    L.append("")
    L.append("| Spike | Report | State | Units gated | Days | Needs |")
    L.append("|---|---|---|---|---|---|")
    detail = []
    for label, key, units, needs in SPIKE_GATES:
        have, names = report_state(key, STATE_NAMES.get(key))
        if key == "S2":
            state = "report present (GO); real-AWS confirmation not run"
        elif key == "S8":
            state = "report present (GO-WITH-CHANGES); re-run and Neon parity not run"
        elif have:
            state = "run"
        elif key in AWS_PENDING:
            state = "**not run** (blocked: AWS sandbox approval; Neon key now due)" if key == "S4" else "**not run** (blocked: AWS sandbox)"
        elif key == "S11":
            state = "**brief missing**"
        else:
            state = "**not run** (brief only)"
        if key == "S10":
            units = sorted(u["id"] for u in counted.values() if u["feature"] == "F27" and re.search(r"queue|worker|sqs", u["title"], re.I) and "post-launch" not in u["title"])
            units.append("F17:F17-U32")
        if units == "F30":
            ids = sorted(s["id"] for s in skipped if s["feature"] == "F30")
            known, missing, days = ids, [], sum(DAYS.get(s["size"], 0) for s in skipped if s["feature"] == "F30")
            tag = "all %d F30 units (not counted)" % len(ids)
        else:
            known = [i for i in units if i in counted or i in skipped_ids]
            missing = [i for i in units if i not in counted and i not in skipped_ids]
            days = sum(counted[i]["duration_days"] for i in known if i in counted) + \
                sum(DAYS.get(s["size"], 0) for s in skipped if s["id"] in known and s["id"] not in counted)
            tag = "%d%s" % (len(known), (" (+%d id not in the table: %s)" % (len(missing), ", ".join(missing))) if missing else "")
        L.append("| %s | %s | %s | %s | %s | %s |" % (label, ", ".join("`%s`" % n for n in names), state, tag, fmt_days(days), esc(needs)))
        detail.append((label, known, missing))
    L.append("")
    L.append("Units per spike:")
    L.append("")
    L.append("| Spike | Unit | Name | Size | Slice |")
    L.append("|---|---|---|---|---|")
    for label, known, _missing in detail:
        short = label.split(" ")[0]
        for i in known:
            if i in counted:
                u = counted[i]
                L.append("| %s | %s | %s | %s | %s |" % (short, i, esc(u["title"]), u["size"], u["slice"] or "-"))
            else:
                s = next(x for x in skipped if x["id"] == i)
                if s["feature"] == "F30":
                    continue
                L.append("| %s | %s | %s | %s | %s |" % (short, i, esc(s["title"]), s["size"], s["slice"]))
    L.append("")
    neon = sorted((u for u in counted.values() if re.search(r"neon", " ".join([u["title"], u["files_raw"], u["acceptance"]]), re.I)), key=lambda u: u["id"])
    byf = Counter(u["feature"] for u in neon)
    L.append("**Units whose title, files or acceptance mention Neon:** %d (%s). They need a real Neon project for their database-backed acceptance, or a documented skip:" % (len(neon), ", ".join("%s %d" % kv for kv in sorted(byf.items()))))
    L.append("")
    L.append(", ".join(u["id"] for u in neon))
    L.append("")
    return "\n".join(L)


def gen_spike_table():
    rows = []
    names = sorted(f for f in os.listdir(REPORTS) if f.endswith("-report.md"))
    rows.append("Reports present in `spikes/reports/` (%d): %s." % (len(names), ", ".join("`%s`" % n.replace("-report.md", "") for n in names)))
    briefs = sorted(f for f in os.listdir(os.path.join(DOCS, "spikes")) if re.match(r"^S\d+[a-z]?-.*\.md$|^SL\d+[a-z]?-.*\.md$", f))
    no_report = []
    for b in briefs:
        key = re.match(r"^(S\d+[a-z]?|SL\d+[a-z]?)-", b).group(1)
        if not os.path.exists(os.path.join(REPORTS, key + "-report.md")):
            no_report.append(key)
    rows.append("")
    rows.append("Briefs without a report (not run): %s. Spike ids with no brief: S11 (listed in `multi-company-deployment.md` D-MC-12 and D-MC-16)." % ", ".join("`%s`" % k for k in no_report))
    return "\n".join(rows)


def gen_sequence(data, counted, skipped):
    L = []
    cp = data["critical_path"]
    L.append("Generated from `work-units.json` (`build.py`): **%d counted units**, critical path **%.1f days (%d units)**, simulated wall clock by parallel workers: %s." % (
        len(counted), data["critical_path_days"], len(cp), ", ".join("%s workers %.1f d" % (k, v) for k, v in data["simulation_days"].items())))
    L.append("")
    L.append("Critical path (the chain that sets the minimum calendar time):")
    L.append("")
    L.append("| # | Unit | Name | Size | Days | Earliest finish (day) |")
    L.append("|---|---|---|---|---|---|")
    for n, i in enumerate(cp, 1):
        u = counted[i]
        L.append("| %d | %s | %s | %s | %s | %s |" % (n, i, esc(u["title"]), u["size"], fmt_days(u["duration_days"]), fmt_days(u["earliest_finish_days"])))
    L.append("")
    lv = defaultdict(lambda: [0, 0.0])
    for u in counted.values():
        l = u["level_after_spikes"] if u["level_after_spikes"] is not None else u["level"]
        lv[l][0] += 1
        lv[l][1] += u["duration_days"]
    L.append("Dependency levels (level 0 = no dependency; a unit can start once every unit of a lower level it depends on is merged):")
    L.append("")
    L.append("| Level | Units | Session-days |")
    L.append("|---|---|---|")
    for l in sorted(lv):
        L.append("| %s | %d | %s |" % ("%s (spike unit F12:F12-U00, level before the spikes)" % l if l == -1 else l, lv[l][0], fmt_days(lv[l][1])))
    L.append("")
    sk_days = sum(DAYS.get(s["size"], 0) for s in skipped)
    L.append("Not on the timeline (after first release): %d units, %.1f days (see `SKIP-LIST.md` section 1)." % (len(skipped), sk_days))
    return "\n".join(L)


def splice(path, key, text):
    with open(path, encoding="utf-8") as fh:
        doc = fh.read()
    b, e = BEGIN % key, END % key
    if b not in doc or e not in doc:
        raise SystemExit("%s: markers for %s missing" % (path, key))
    head, rest = doc.split(b, 1)
    _old, tail = rest.split(e, 1)
    return head + b + "\n" + text.strip("\n") + "\n" + e + tail


def main():
    check = "--check" in sys.argv
    data, counted = load_units()
    skip_text, skipped = gen_skip(data, counted)
    out = {SKIP_MD: None, SEQ_MD: None}
    doc = open(SKIP_MD, encoding="utf-8").read()
    for key, text in (("skipped-units", skip_text), ("external-units", gen_external(data, counted, skipped)), ("spike-reports", gen_spike_table())):
        tmp = SKIP_MD + ".tmp"
        open(tmp, "w", encoding="utf-8").write(doc)
        doc = splice(tmp, key, text)
        os.remove(tmp)
    out[SKIP_MD] = doc
    sdoc = open(SEQ_MD, encoding="utf-8").read()
    tmp = SEQ_MD + ".tmp"
    open(tmp, "w", encoding="utf-8").write(sdoc)
    out[SEQ_MD] = splice(tmp, "timeline", gen_sequence(data, counted, skipped))
    os.remove(tmp)
    stale = False
    for path, text in out.items():
        cur = open(path, encoding="utf-8").read()
        if cur != text:
            stale = True
            if not check:
                open(path, "w", encoding="utf-8").write(text)
    print("skipped_units=%d skipped_days=%.1f counted_units=%d critical_path=%.1f days (%d units) %s" % (
        len(skipped), sum(DAYS.get(s["size"], 0) for s in skipped), len(counted), data["critical_path_days"], len(data["critical_path"]),
        ("STALE" if check and stale else "written" if stale else "unchanged")))
    if check and stale:
        sys.exit(1)


if __name__ == "__main__":
    main()
