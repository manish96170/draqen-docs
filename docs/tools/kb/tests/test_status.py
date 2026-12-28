import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import status as s  # noqa: E402


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def unit(uid, feature, **extra):
    row = {"id": uid, "feature": feature, "title": "t", "acceptance": "a"}
    row.update(extra)
    return row


UNITS = [
    unit("F00:U01", "F00"),
    unit("F00:U02", "F00", title="**MERGED Dec 4 2026, PR #5** x"),
    unit("F02:F02-01", "F02"),
    unit("F10:U-F10-92", "F10"),
    unit("F13:KB-02", "F13"),
    unit("F14:U-03", "F14"),
    unit("F00:U03", "F00"),
    unit("F00:U04", "F00"),
    unit("F00:U05", "F00"),
]


def claim(unit_id, status, name=None):
    return {"file": (name or unit_id) + ".md", "unit": unit_id, "status": status}


def pr(n, title):
    return {"number": n, "title": title}


class AliasTests(unittest.TestCase):
    def test_aliases(self):
        self.assertIn("F00-U28", s.aliases("F00:U28", "F00"))
        self.assertIn("F02-01", s.aliases("F02:F02-01", "F02"))
        self.assertIn("F10-92", s.aliases("F10:U-F10-92", "F10"))
        self.assertIn("F13-KB-02", s.aliases("F13:KB-02", "F13"))
        self.assertIn("F14-U-03", s.aliases("F14:U-03", "F14"))


class ComputeTests(unittest.TestCase):
    def st(self, claims=(), prs=()):
        return s.compute(UNITS, list(claims), list(prs))

    def test_by_pr_title(self):
        d = self.st(prs=[pr(1, "feat: clock (F00-U01)"), pr(2, "F13-KB-02: paste"), pr(3, "F10-92 migrations"),
                         pr(4, "F14-U-03: x")])
        for uid in ["F00:U01", "F13:KB-02", "F10:U-F10-92", "F14:U-03"]:
            self.assertEqual(d["units"][uid]["status"], "built", uid)

    def test_prefix_is_not_a_match(self):
        d = self.st(prs=[pr(1, "F00-U010 other")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "not_confirmed")
        self.assertIn("F00-U010", d["pr_refs_not_in_table"])

    def test_row_merged(self):
        self.assertEqual(self.st()["units"]["F00:U02"]["status"], "built")

    def test_claim_merged_and_open(self):
        d = self.st(claims=[claim("F02-01", "merged"), claim("F00-U03", "claimed")])
        self.assertEqual(d["units"]["F02:F02-01"]["status"], "built")
        self.assertEqual(d["units"]["F00:U03"]["status"], "in_progress")

    def test_open_claim_with_merged_pr_is_built(self):
        d = self.st(claims=[claim("F00-U03", "in-review")], prs=[pr(9, "F00-U03: x")])
        self.assertEqual(d["units"]["F00:U03"]["status"], "built")

    def test_undecidable(self):
        d = self.st(claims=[claim("F00-U04", "weird"), claim("F00-U05", "released")],
                    prs=[pr(1, "Revert F00-U01")])
        self.assertEqual(d["undecidable"], ["F00:U01", "F00:U04"])

    def test_revert_titled_fix_pr_with_clean_unit_pr_is_built(self):
        d = self.st(prs=[pr(1, "feat: queues (F00-U01)"), pr(2, "fix: revert dotted names (F00-U01-fix)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "built")
        self.assertEqual(d["undecidable"], [])

    def test_full_revert_fix_pr_stays_undecidable(self):
        for title in ["fix: revert F00-U01 completely (F00-U01-fix)", "fix: revert F00-U01 (F00-U01-fix)",
                      "fix: full revert (F00-U01-fix)", "fix: revert dotted names, all of it (F00-U01-fix)"]:
            d = self.st(prs=[pr(1, "feat: queues (F00-U01)"), pr(2, title)])
            self.assertEqual(d["units"]["F00:U01"]["status"], "undecidable", title)

    def test_non_matching_fix_title_is_built_as_on_main(self):
        d = self.st(prs=[pr(1, "feat: queues (F00-U01)"), pr(2, "fix: dotted ticks (F00-U01-fix)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "built")

    def test_partial_revert_fix_pr_is_built(self):
        d = self.st(prs=[pr(1, "feat: queues (F00-U01)"), pr(2, "fix: partial revert of ticks (F00-U01-fix)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "built")

    def test_revert_titled_fix_pr_alone_is_undecidable(self):
        d = self.st(prs=[pr(2, "fix: revert dotted names (F00-U01-fix)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "undecidable")

    def test_suspect_title_on_unit_pr_still_undecidable(self):
        d = self.st(prs=[pr(1, "feat: queues (F00-U01)"), pr(2, "Revert queues (F00-U01)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "undecidable")
        d = self.st(prs=[pr(3, "feat: partial queues (F00-U01)")])
        self.assertEqual(d["units"]["F00:U01"]["status"], "undecidable")

    def test_released_alone_is_not_confirmed(self):
        d = self.st(claims=[claim("F00-U05", "released")])
        self.assertEqual(d["units"]["F00:U05"]["status"], "not_confirmed")

    def test_released_with_pr_is_built(self):
        d = self.st(claims=[claim("F00-U05", "released")], prs=[pr(1, "F00-U05 x")])
        self.assertEqual(d["units"]["F00:U05"]["status"], "built")

    def test_claims_without_unit(self):
        d = self.st(claims=[claim("KB-0", "claimed")])
        self.assertEqual(d["claims_without_unit"], ["KB-0.md"])

    def test_feature_rollup(self):
        d = self.st(prs=[pr(1, "F00-U01")])
        self.assertEqual(d["features"]["F00"]["status"], "partly_built")
        self.assertEqual(d["features"]["F00"]["units"], 5)
        self.assertEqual(d["features"]["F13"]["status"], "not_confirmed")

    def test_deterministic(self):
        a = s.dumps(self.st(prs=[pr(1, "F00-U01"), pr(2, "F00-U03")]))
        b = s.dumps(self.st(prs=[pr(2, "F00-U03"), pr(1, "F00-U01")]))
        self.assertEqual(a, b)
        self.assertNotIn("time", a.lower().replace("not_confirmed", ""))


class MainTests(unittest.TestCase):
    def setup_root(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "docs/tools/work-units"))
        os.makedirs(os.path.join(d, "docs/build/claims"))
        with open(os.path.join(d, "docs/tools/work-units/work-units.csv"), "w") as f:
            f.write("id,feature,title,acceptance\nF00:U01,F00,a,b\nF00:U02,F00,a,b\n")
        with open(os.path.join(d, "docs/build/claims/F00-U02.md"), "w") as f:
            f.write("# x\n\n- Unit: F00-U02\n- Status: bogus\n")
        prs = os.path.join(d, "prs.json")
        with open(prs, "w") as f:
            json.dump([{"number": 1, "title": "F00-U01 x"}], f)
        return d, prs

    def test_check_new_undecidable_only(self):
        d, prs = self.setup_root()
        base = os.path.join(d, "base.txt")
        args = ["--root", d, "--prs-json", prs, "--baseline", base, "--check"]
        self.assertEqual(s.main(args, out=io.StringIO()), 1)
        with open(base, "w") as f:
            f.write("# c\nF00:U02\n")
        self.assertEqual(s.main(args, out=io.StringIO()), 0)

    def test_write_only_when_changed(self):
        d, prs = self.setup_root()
        outp = os.path.join(d, "status.json")
        args = ["--root", d, "--prs-json", prs, "--output", outp, "--baseline", os.path.join(d, "b.txt")]
        o1 = io.StringIO()
        s.main(args, out=o1)
        self.assertIn("wrote", o1.getvalue())
        mt = os.path.getmtime(outp)
        o2 = io.StringIO()
        s.main(args, out=o2)
        self.assertNotIn("wrote", o2.getvalue())
        self.assertEqual(mt, os.path.getmtime(outp))
        self.assertEqual(_load(outp)["units"]["F00:U01"]["status"], "built")


if __name__ == "__main__":
    unittest.main()


class FlagTests(unittest.TestCase):
    def test_flags_are_overlays(self):
        base = s.compute(UNITS, [claim("F00:U01", "merged"), claim("F00:U03", "claimed")], [])
        c = claim("F00:U01", "merged")
        c["flags"] = {"partial": True, "partial_note": "n"}
        flagged = s.compute(UNITS, [c, dict(claim("F00:U03", "claimed"), flags={"blocked_by": "F00:U01"})], [])
        self.assertEqual(flagged["units"]["F00:U01"]["flags"], ["partial"])
        self.assertEqual(flagged["units"]["F00:U03"]["flags"], ["blocked"])
        for k in ("built", "in_progress", "not_confirmed", "units"):
            self.assertEqual(flagged["features"]["F00"][k], base["features"]["F00"][k])
        self.assertEqual(flagged["features"]["F00"]["partial"], 1)
        self.assertEqual(flagged["features"]["F00"]["blocked"], 1)

    def test_bad_flag_is_reported(self):
        d = s.compute(UNITS, [], [], {"F00:U01": {"partial": True}, "F99:X": {"blocked_by": "y"}})
        self.assertEqual(len(d["flag_problems"]), 2)

    def test_claim_lines_parse(self):
        with tempfile.TemporaryDirectory() as t:
            d = os.path.join(t, "docs", "build", "claims")
            os.makedirs(d)
            with open(os.path.join(d, "F00-U01.md"), "w") as f:
                f.write("- Unit: F00:U01\n- Status: merged\n- partial: true\n- partial_note: x y\n- blocked_by: F00-U02\n")
            c = s.load_claims(t)[0]
            self.assertEqual(c["flags"], {"partial": True, "partial_note": "x y", "blocked_by": "F00-U02"})
